import { createClient } from "npm:@supabase/supabase-js@2";

const URL_ = Deno.env.get("SUPABASE_URL")!;
const db = createClient(URL_, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);
const SITE = Deno.env.get("SITE_URL")!;
const SECRET = Deno.env.get("SECRET")!;
const FN = `${URL_}/functions/v1/api`;
const STEAM = "https://steamcommunity.com/openid/login";
const cors = {
  "Access-Control-Allow-Origin": new URL(SITE).origin,
  "Access-Control-Allow-Headers": "authorization, content-type",
};
const json = (b: unknown, status = 200) => Response.json(b, { status, headers: cors });

async function sign(data: string) {
  const enc = new TextEncoder();
  const key = await crypto.subtle.importKey("raw", enc.encode(SECRET),
    { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const mac = await crypto.subtle.sign("HMAC", key, enc.encode(data));
  return [...new Uint8Array(mac)].map((x) => x.toString(16).padStart(2, "0")).join("");
}

async function auth(req: Request) {
  const [id, exp, mac] = (req.headers.get("authorization") ?? "").replace("Bearer ", "").split(".");
  if (!mac || Number(exp) < Date.now() || mac !== await sign(`${id}.${exp}`)) return null;
  return Number(id);
}

async function dota(path: string) {
  const r = await fetch(`https://api.opendota.com/api/players/${path}`);
  if (!r.ok) throw new Error("OpenDota недоступен");
  return r.json();
}

async function sync(id: number) {
  const p = await dota(`${id}`);
  const matches = await dota(`${id}/matches?lobby_type=7&limit=50`);
  const up = await db.from("users").upsert({
    id, name: p.profile?.personaname ?? String(id),
    avatar: p.profile?.avatarfull ?? null, rank: p.rank_tier ?? null,
  });
  if (up.error) throw up.error;
  const rows = matches.filter((m: any) => m.radiant_win !== null).map((m: any) => ({
    user_id: id, match_id: m.match_id, end_at: m.start_time + m.duration,
    win: (m.player_slot < 128) === m.radiant_win,
  }));
  if (rows.length) await db.from("games").upsert(rows, { ignoreDuplicates: true });
}

// все пользователи сайта, порциями по 1000
async function board() {
  const all: any[] = [];
  for (let from = 0; ; from += 1000) {
    const { data, error } = await db.from("weekly").select()
      .order("gain", { ascending: false }).order("id").range(from, from + 999);
    if (error) throw error;
    all.push(...data);
    if (data.length < 1000) return all;
  }
}

async function state(id: number) {
  const { data: user } = await db.from("users").select().eq("id", id).single();
  const { data: games } = await db.from("games").select().eq("user_id", id)
    .order("end_at", { ascending: false }).limit(50);
  const delta = (g: any) => g.exact ?? (g.win ? 25 : -25);
  const list = (games ?? []).map((g) => ({ ...g, delta: delta(g) }));
  const mmr = user.base === null ? null
    : list.filter((g) => g.end_at > user.since).reduce((s, g) => s + g.delta, user.base);
  return { user, mmr, games: list };
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { headers: cors });
  const url = new URL(req.url);
  const route = url.pathname.split("/").pop();
  const q = url.searchParams;
  try {
    if (route === "login") {
      const sel = "http://specs.openid.net/auth/2.0/identifier_select";
      return Response.redirect(`${STEAM}?` + new URLSearchParams({
        "openid.ns": "http://specs.openid.net/auth/2.0", "openid.mode": "checkid_setup",
        "openid.return_to": `${FN}/callback?n=${encodeURIComponent(q.get("n") ?? "")}`,
        "openid.realm": new URL(URL_).origin, "openid.identity": sel, "openid.claimed_id": sel,
      }));
    }
    if (route === "callback") {
      const m = q.get("openid.claimed_id")?.match(/^https:\/\/steamcommunity\.com\/openid\/id\/(\d{17})$/);
      const signed = (q.get("openid.signed") ?? "").split(",");
      const body = new URLSearchParams([...q].filter(([k]) => k.startsWith("openid.")));
      body.set("openid.mode", "check_authentication");
      const ok = m && q.get("openid.op_endpoint") === STEAM &&
        q.get("openid.return_to")?.startsWith(`${FN}/callback?`) &&
        signed.includes("claimed_id") && signed.includes("return_to") &&
        (await (await fetch(STEAM, { method: "POST", body })).text()).includes("is_valid:true");
      if (!ok) return new Response("Login failed", { status: 401 });
      const id = Number(BigInt(m![1]) - 76561197960265728n);
      await sync(id);
      const data = `${id}.${Date.now() + 30 * 864e5}`;
      return Response.redirect(`${SITE}#token=${data}.${await sign(data)}&n=${encodeURIComponent(q.get("n") ?? "")}`);
    }
    if (route === "overlay") {
      // публичные данные только для зарегистрированных пользователей
      const id = Number(q.get("id"));
      const { data } = await db.from("users").select("id").eq("id", id).maybeSingle();
      if (!data) return json({ error: "Сначала войдите на сайте" }, 404);
      await sync(id);
      const s = await state(id);
      return json({ rank: s.user.rank, mmr: s.mmr, delta: s.games[0]?.delta ?? null });
    }
    if (route === "board") return json({ board: await board() });
    const me = await auth(req);
    if (!me) return json({ error: "Нужен вход" }, 401);
    if (route === "mmr" && req.method === "POST") {
      const value = Number((await req.json()).mmr);
      if (!Number.isInteger(value) || value < 0 || value > 20000) return json({ error: "Неверный MMR" }, 400);
      await sync(me);
      const s = await state(me);
      const fresh = s.games.filter((g) => g.end_at > s.user.since);
      if (s.user.base !== null && fresh.length === 1) {
        await db.from("games").update({ exact: value - s.user.base })
          .eq("user_id", me).eq("match_id", fresh[0].match_id);
      }
      await db.from("users").update({ base: value, since: Math.floor(Date.now() / 1000) }).eq("id", me);
    } else if (route === "friend" && req.method === "POST") {
      const friend = Number((await req.json()).id);
      const { error } = await db.from("friends").upsert({ user_id: me, friend_id: friend });
      if (error) return json({ error: "Друг должен сначала войти на сайт" }, 400);
    } else {
      await sync(me);
    }
    const { data: f } = await db.from("friends").select("friend_id").eq("user_id", me);
    return json({ ...await state(me), friends: (f ?? []).map((x) => x.friend_id), board: await board() });
  } catch (e) {
    console.error(e);
    return json({ error: "Сервис недоступен, попробуйте позже" }, 502);
  }
});
