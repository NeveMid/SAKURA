create table users(id bigint primary key, name text, avatar text, rank int,
  base int, since bigint default 0);
create table games(user_id bigint references users on delete cascade, match_id bigint,
  end_at bigint, win boolean, exact int, primary key(user_id, match_id));
create table friends(user_id bigint references users on delete cascade,
  friend_id bigint references users on delete cascade, primary key(user_id, friend_id));
-- Доступ только через функцию (service role)
alter table users enable row level security;
alter table games enable row level security;
alter table friends enable row level security;
create view weekly with (security_invoker=true) as
  select u.id, u.name, u.avatar, u.rank,
    coalesce(sum(case when g.win then 25 else -25 end),0)::int as gain
  from users u left join games g on g.user_id=u.id
    and g.end_at > extract(epoch from now()) - 604800
  group by u.id;
