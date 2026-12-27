// Теги пользователей и вкладка «Админ». Подключается в конце index.html.
(() => {
  const LOOK = { Carry: ["⚔", "#ff9f43"], Mid: ["◎", "#38bdf8"], Offlane: ["⛨", "#a3e635"], Support: ["✚", "#34d399"],
    "Hard Support": ["✦", "#22d3ee"], "Капитан": ["♛", "#facc15"], Rampage: ["♨", "#ff5a36"], "Вардер": ["◉", "#c084fc"],
    "Лесник": ["♣", "#4ade80"], "Тиммейт года": ["♥", "#f472b6"] };

  document.head.append(Object.assign(document.createElement("style"), { textContent: `
.gtags{display:inline-flex;flex-wrap:wrap;justify-content:center;gap:8px;vertical-align:middle}
.gtag{display:inline-flex;align-items:center;gap:6px;padding:3px 14px;border-radius:30px;font-size:.8em;white-space:nowrap;color:color-mix(in srgb,var(--t) 35%,#fff);border:1px solid var(--t);background:color-mix(in srgb,var(--t) 14%,transparent);box-shadow:0 0 12px color-mix(in srgb,var(--t) 70%,transparent),inset 0 0 8px color-mix(in srgb,var(--t) 35%,transparent);text-shadow:0 0 8px var(--t)}
#mytags{display:flex;justify-content:center;margin-bottom:10px}
#adm{text-align:center}#adm select{margin:8px}
#adm label{display:inline-flex;gap:6px;margin:8px;align-items:center}` }));

  const name = (t) => `${LOOK[t]?.[0] || ""}\uFE0E ${t}`;
  let last, info = { tags: [] };
  const of = (id) => info.tags.find((x) => x.id === id)?.tags || [];
  const chips = (id) => {
    const box = el("span", "", "gtags");
    box.append(...of(id).map((t) => {
      const chip = el("span", name(t), "gtag");
      chip.style.setProperty("--t", LOOK[t]?.[1] || "#ff3b5c");
      return chip;
    }));
    return box;
  };

  // вкладка «Админ»
  const tab = el("a", "Админ"), card = el("div", "", "card");
  const who = el("select"), list = el("div"), save = el("button", "Выдать теги"), note = el("p");
  tab.href = "#!"; tab.dataset.go = "adm"; tab.hidden = true;
  card.id = "adm"; card.hidden = true;
  document.querySelector('[data-go="hist"]').after(tab);
  $("app").append(card);
  views.adm = [card];
  tab.onclick = (e) => { e.preventDefault(); show("adm"); };
  const boxes = Object.keys(LOOK).map((t) => {
    const label = el("label"), check = el("input");
    check.type = "checkbox"; check.value = t;
    label.append(check, name(t));
    list.append(label);
    return check;
  });
  const fill = () => boxes.forEach((c) => (c.checked = of(Number(who.value)).includes(c.value)));
  who.onchange = () => { note.textContent = ""; fill(); };
  card.append(el("h2", "Теги пользователей (до 3)"), who, list, save, note);

  async function tagsApi(body) {
    const r = await fetch(API + "/tags", {
      method: body ? "POST" : "GET",
      headers: { authorization: "Bearer " + token, "content-type": "application/json" },
      body: body && JSON.stringify(body),
    });
    const d = await r.json();
    if (!r.ok) throw new Error(`Сервер: ${d.error || d.message || "ошибка"} (${r.status})`);
    if (!d.tags) throw new Error("В функции api нет блока тегов или не нажат Deploy");
    return d;
  }
  function draw() {
    let mine = $("mytags");
    if (!mine) {
      mine = el("div"); mine.id = "mytags";
      document.querySelector("#pf h2").after(mine);
    }
    mine.replaceChildren(chips(last.user.id));
    [...$("board").children].forEach((row, i) => {
      row.querySelector(".gtags")?.remove();
      if (last.board[i]) row.querySelector(".grow").append(" ", chips(last.board[i].id));
    });
  }
  save.onclick = async () => {
    try {
      info = await tagsApi({ id: Number(who.value), tags: boxes.filter((c) => c.checked).map((c) => c.value) });
      draw(); fill(); note.textContent = "Сохранено";
    } catch (e) { note.textContent = e.message; }
  };

  let dirty = false; // не сбивать отмеченные галочки при обновлении
  list.onchange = () => (dirty = true);
  save.addEventListener("click", () => (dirty = false));
  who.addEventListener("change", () => (dirty = false));

  const base = render;
  render = function (d) {
    base(d);
    last = d;
    tab.hidden = !ADMINS.includes(d.user.id);
    if (who.options.length !== d.board.length) {
      const chosen = who.value;
      who.replaceChildren(...d.board.map((u) => new Option(u.name, u.id)));
      if (chosen) who.value = chosen;
    }
    tagsApi().then((x) => { info = x; draw(); if (!dirty) fill(); })
      .catch((e) => (note.textContent = e.message));
  };
  call("me");
})();
