// Handheld widget: is the board on, what is on its screen, and one tap into each game's phone controller.
// Reads the board through its read-only share card. Starting games needs the private board link,
// so the keys open the Handheld web app, which sends the command.
const SHARE = "c387c0c8feb95356cf3fa37216be3f54fad4ccd78a0371ed22ce7d84f67d95af";
const APP = "https://hmmp12.github.io/handheld/";
const GAMES = [["menu", "Remote"], ["snake", "Snake"], ["pong", "Pong"], ["invaders", "Invaders"], ["breakout", "Breakout"], ["tetris", "Tetris"], ["asteroids", "Asteroids"], ["globe", "Globe"]];
const NAME = Object.fromEntries(GAMES);
const SAYS = { menu: "Choosing a game", starting: "Starting", ready: "Ready", play: "Playing", pause: "Paused", over: "Game over" };
const REFRESH = 15;

const FULL = { maxWidth: "infinity", maxHeight: "infinity" };
const system = ({ ground = { light: "#FFFFFF", dark: "#1F1F1F" }, well = { light: "#F4F4F4", dark: "#2C2C2C" }, ink = { light: "#1A1A1A", dark: "#EFEFEF" }, gray = { light: "#1A1A1AB3", dark: "#EFEFEFB3" }, accent = ink, muted = { light: "#1A1A1A9E", dark: "#EFEFEF8C" } } = {}) => {
  const t = (s, font, weight, o = {}) => Text(String(s), { font, weight, color: ink, lineLimit: 1, ...o }), pill = (label, color, { icon, font = 15, ...o }) => HStack({ spacing: 6, clip: "capsule", ...o }, icon ? Icon(icon, { font: 17, weight: "semibold", color }) : null, t(label, font, "semibold", { color, padding: { trailing: icon ? 4 : 0 } }));
  return { ground, well, ink, gray, accent, muted, t, second: (s, font = 15, o = {}) => t(s, font, "regular", { color: gray, ...o }),
    round: (icon, label, action, args, o = {}) => Button({ action, args }, Icon(icon, { label, font: 17, color: gray, width: 32, height: 32, ...o })),
    root: { containerBackground: { linear: [ground, ground] }, tint: accent, color: ink, lineGap: 3, padding: 4, ...FULL } }; };

// Palette: white card, black ink, International Klein Blue for the game on screen, green or grey for the power light.
const PAL = { ground: { light: "#FFFFFF", dark: "#0E0E10" }, well: { light: "#EFEFF2", dark: "#202024" }, ink: { light: "#111111", dark: "#F2F2F4" },
  gray: { light: "#111111B3", dark: "#F2F2F4B3" }, muted: { light: "#1111119E", dark: "#F2F2F48C" }, accent: { light: "#002FA7", dark: "#2F55E0" } };
const LIT = { light: "#1E7B34", dark: "#30B350" }, DARK = { light: "#8E8E93", dark: "#55555B" };

const ms = t => (t > 1e12 ? t : t * 1000);
const dur = s => { s = Math.round(s || 0); const d = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.floor(s % 3600 / 60); return d ? d + "d " + h + "h" : h ? h + "h " + m + "m" : m + "m"; };
async function get(url, headers, name) {
  const r = await fetch(url, headers ? { headers } : {});
  if (r.status === 404) return null;   // the store drops a board's values some time after it goes off
  if (!r.ok) throw new Error("HTTP " + r.status + " for " + name + ": " + (await r.text()).slice(0, 200));
  return r.json();
}

widget = {
  layout: 2,
  initialState: { at: 0, seen: 0, on: false, act: "", st: "", sc: 0, op: 0, temp: null, rssi: null, up: null, temps: [] },
  refreshMinutes: REFRESH,
  async load(ctx) {
    const card = await get("https://statevec.com/v/" + SHARE, null, "board card");
    const v = card && card.val;
    if (!v || !v.base) throw new Error("Board card not found");
    const hd = { "x-statevec-key": v.api_key };
    const [fd, st] = await Promise.all([get(v.base + "/v/" + v.feed, hd, "readings"), get(v.base + "/v/" + v.status, hd, "status")]);
    const rows = fd && Array.isArray(fd.val) ? fd.val : [], last = rows[rows.length - 1] || {}, sv = (st && st.val) || {};
    const seen = Math.max(fd && fd.ts ? ms(fd.ts) : 0, st && st.ts ? ms(st.ts) : 0);
    const now = (fd && fd.now) || (st && st.now) ? ms((fd && fd.now) || st.now) : ctx.now;
    Object.assign(ctx.state, { at: ctx.now, seen, on: seen > 0 && now - seen < 90000, act: last.act || "", st: last.st || "", sc: +last.sc || 0, op: +last.op || 0,
      temp: typeof last.temp === "number" ? last.temp : null, rssi: sv.rssi ?? last.rssi ?? null, up: sv.up ?? last.up ?? null,
      temps: rows.map(r => r.temp).filter(x => typeof x === "number").slice(-40) });
  },
  actions: {
    async refresh(ctx) { await widget.load(ctx); },
  },
  leftOut: { small: ["refresh"] },
  render(ctx) {
    const S = system(PAL), { t, second } = S, f = ctx.family, s = ctx.state, W = ctx.width, H = ctx.height;
    const root = { ...S.root, align: "leading", spacing: 0 }, LEFT = { maxWidth: "infinity", frameAlign: "leading" };
    const known = s.at > 0, on = known && s.on, game = on && NAME[s.act] && s.act !== "menu" ? s.act : "", cur = on ? game || "menu" : "";
    const status = !known ? "Checking" : on ? "Online" : "Offline";
    const title = !known ? "Handheld" : on ? (game ? NAME[game] : "Menu") : "Switched off";
    const score = game === "pong" ? "You " + s.sc + " : " + s.op : "score " + s.sc;
    const detail = on ? (game ? [SAYS[s.st] || "Playing", s.st === "play" || s.st === "over" ? score : ""].filter(Boolean).join(", ") : "Choosing a game") : "";
    const stale = known && ctx.now - s.at > 2 * REFRESH * 60000;
    const f_ = ctx.units.temperature === "fahrenheit", temp = s.temp == null ? "–" : Math.round(f_ ? s.temp * 9 / 5 + 32 : s.temp) + (f_ ? " °F" : " °C");
    // The power light: a flat disc, green when the board is online, grey when it is off.
    const light = d => ZStack({ width: d, height: d }, Circle({ fill: on ? LIT : DARK, width: d, height: d }),
      Icon("game-controller", { font: d >= 56 ? 28 : 17, style: "fill", color: PAL.ground, label: status }));
    // A line under the title: what the game is doing, or when the board was last seen.
    const sub = font => on ? second(detail, font, LEFT)
      : s.seen ? HStack({ spacing: 4, ...LEFT }, second("Last seen", font, { fixedSize: true }), Text({ date: s.seen, style: "relative", font, color: S.gray, lineLimit: 1 }))
      : second(known ? "No readings" : "One moment", font, LEFT);
    const checked = font => stale ? HStack({ spacing: 4, ...LEFT }, second("Checked", font, { fixedSize: true }), Text({ date: s.at, style: "relative", font, color: S.gray, lineLimit: 1 })) : null;
    // A key: opens the Handheld app straight into that game's controller. The game on screen is filled blue.
    const key = (id, name, h, font) => Link(APP + "#" + id, Text(name, { font, weight: "semibold", color: id === cur ? "#FFFFFF" : S.ink, lineLimit: 1,
      maxWidth: "infinity", height: h, background: id === cur ? PAL.accent : S.well, cornerRadius: 3 }));
    const keys = (list, cols, h, font, gap) => VStack({ spacing: gap, maxWidth: "infinity", margin: { horizontal: -4 } },
      Array.from({ length: Math.ceil(list.length / cols) }, (_, r) => HStack({ spacing: gap, maxWidth: "infinity" }, list.slice(r * cols, r * cols + cols).map(([id, n]) => key(id, n, h, font)))));
    // Medium has room for 6 keys: Breakout and Asteroids are reached through Remote (the board menu).
    const SIX = GAMES.filter(([id]) => id !== "breakout" && id !== "asteroids");
    const ROOM = H - 40;   // inside the host margins (16 a side) and the root padding (4 a side)
    const refresh = S.round("arrow-clockwise", "Refresh", "refresh", {}, { frameAlign: "topTrailing" });

    if (f === "small") {
      const line = on ? (game ? (s.st === "play" ? (game === "pong" ? "You " + s.sc + " : " + s.op : "Score " + s.sc) : s.st === "over" ? "Final " + (game === "pong" ? s.sc + " : " + s.op : s.sc) : SAYS[s.st] || "Playing") : "Pick a game") : null;
      return VStack(root,
        HStack({ spacing: 8, height: 32, ...LEFT }, light(32), VStack({ align: "leading", spacing: 2 }, second("Handheld", 13), t(status, 15, "semibold"))),
        Spacer({ minLength: 4 }),
        VStack({ align: "leading", spacing: 6, ...LEFT }, t(title, 17, "bold", { ...LEFT, accentable: true }),
          line ? second(line, 15, { ...LEFT, contentTransition: "numericText" }) : sub(15)),
        Spacer({ minLength: 4 }),
        Link(on ? APP + "#" + cur : APP, Text(on ? "Controller" : "Open app", { font: 15, weight: "semibold", color: PAL.ground, lineLimit: 1,
          maxWidth: "infinity", height: 36, background: S.ink, cornerRadius: 3, margin: { horizontal: -4 } })));
    }
    if (f === "medium") {
      const brief = !game ? title : NAME[game] + " · " + (s.st === "play" ? score : s.st === "over" ? "final " + (game === "pong" ? s.sc + " : " + s.op : s.sc) : SAYS[s.st] || "Playing");
      return VStack(root,
        HStack({ spacing: 10, height: 40, ...LEFT }, light(40),
          VStack({ align: "leading", spacing: 2, ...LEFT }, second("Handheld · " + status, 13), t(brief, 15, "semibold", { ...LEFT, contentTransition: "numericText" })),
          refresh),
        Spacer({ minLength: 10 }),
        keys(SIX, 3, 32, 13, 8));
    }
    // Large and extra large: the light and title on top, 3 facts, then the keys.
    const head = HStack({ align: "top", spacing: 14, height: 76, ...LEFT }, light(64),
      VStack({ align: "leading", spacing: 2, ...LEFT }, second("Handheld · " + status, 15), t(title, 28, "bold", { ...LEFT, accentable: true }), sub(15)), refresh);
    const fact = (label, value) => VStack({ align: "leading", spacing: 2, maxWidth: "infinity", frameAlign: "leading" }, second(label, 13), t(on ? value : "–", 15, "semibold", { monospacedDigit: true }));
    const facts = HStack({ spacing: 12, height: 38, ...LEFT }, fact("Wi-Fi", s.rssi == null ? "–" : s.rssi + " dBm"), fact("Chip", temp), fact("Running for", s.up == null ? "–" : dur(s.up)));
    const foot = checked(13);
    if (f === "large") return VStack(root, head, Spacer({ minLength: 12 }), facts, Spacer({ minLength: 12 }), keys(GAMES, 2, Math.floor((ROOM - 76 - 38 - 24 - 24 - (foot ? 22 : 0)) / 4), 15, 8), foot ? Spacer({ minLength: 6 }) : null, foot);
    // Extra large adds the chip temperature over the recent readings, when there are any.
    const temps = s.temps || [], hasChart = on && temps.length >= 2;
    const chartH = 120;
    const chart = hasChart ? VStack({ align: "leading", spacing: 6, maxWidth: "infinity" },
      HStack({ ...LEFT }, second("Chip temperature, recent readings", 13, LEFT), t(temp, 13, "semibold", { fixedSize: true })),
      Chart({ type: "line", data: temps.map((y, i) => ({ x: i, y: f_ ? y * 9 / 5 + 32 : y })), color: PAL.accent, lineWidth: 2.5, mark: { at: -1, dot: 8 }, xAxis: false, yAxis: false, height: chartH, maxWidth: "infinity" })) : null;
    const keyH = Math.floor((ROOM - 76 - 38 - 24 - 24 - (hasChart ? chartH + 22 + 16 : 0) - (foot ? 22 : 0)) / 4);
    return VStack(root, head, Spacer({ minLength: 12 }), facts, Spacer({ minLength: 12 }), keys(GAMES, 2, keyH, 15, 8), hasChart ? Spacer({ minLength: 16 }) : null, chart, foot ? Spacer({ minLength: 6 }) : null, foot);
  },
};
