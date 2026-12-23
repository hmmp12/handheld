// Handheld globe: the Earth as the handheld's Globe screen draws it. Dotted land on a blue ball, the night side
// darker and moving through the day, Sydney and London marked in yellow, their clocks live.
// Land: the handheld's own 96 x 48 land map (carried over from the Foundry build; origin not recorded).
// Sun: approximate solar coordinates (US Naval Observatory), checked against PyEphem to within 0.02 degrees, 2026 to 2028.
const LAND = "000000000000000000000000000000fef8070000000000000000fcffff1ffc38000f00000080ffffff0f78c0877ff00141c0ff1fff0700e0fcffff01f9ffff7ffe07f8ffffffffffffffffff7e1efcfffffffffffcffff7f3c0cfefffffffffff8fffff900c0feffffffff3f30f0ffff03e0ffffffff7f0e00f0ffff03e0ffffffff7f0600c0ffff03c0ff8fffff7f0000c0ffff00e0ff8fffff7f0000c0ff1f00e0fd9fffff27000080ff0f00e0ff9fffff3f000000ff0700e0ffffffff1d000000fe0f00f0ffffffff010000007c0e00f8ffffffff01006000f83f00f8fffffc7f01000000f07b00f8ffff78be01000000803300f8ff3f38bc0300000000fe01f8ff3f309c0300000000fc07f0ff3f20ce0300000000fc0700fc1f00ee0700000000fc3f00fc0f00fc7f01000000fc7f00fc0700f8ff07000000fc7f00f80700f0fb0d000000f83f00f83700007e10010000f83f00f83f00007f90000000e03f00f83b00c0ff19000000e01f00f81b00c0ff01000000f00f00f00100c0ff01000000f00700f00100c0ff01000000f00300700000c0f141000000f0010000000000e0e0000000f0000000000000c070000000780000000004000030000000b80100000004000000000000700000000000000000000000000000000000000000000000000100000000000000000000e0010000f0e2ff7f00000000f000c0ffffffffff3f00fcffff00f8ffffffffff3ff0ffff7fdcffffffffffff1ff0ffffffffffffffffffff1fffffffffffffffffffffffffffffffffffffffffffffffff";
const BITS = Array.from({ length: 576 }, (_, i) => parseInt(LAND.substr(i * 2, 2), 16));
const RAD = Math.PI / 180;
const isLand = (lat, lon) => { const c = Math.min(95, Math.floor((lon + Math.PI) / (2 * Math.PI) * 96)), r = Math.min(47, Math.floor((Math.PI / 2 - lat) / Math.PI * 48)), i = r * 96 + c; return (BITS[i >> 3] >> (i & 7)) & 1; };
const CITIES = [{ id: "SYD", name: "Sydney", zone: "Australia/Sydney", lat: -33.87, lon: 151.21 }, { id: "LON", name: "London", zone: "Europe/London", lat: 51.51, lon: -0.13 }];
const VIEW = { lon: 75 * RAD, lat: 0 };   // faces the Indian Ocean, so both cities are on the visible side
const APP = "https://hmmp12.github.io/handheld/#globe";   // opens the Handheld app and starts Globe on the board
// The handheld's screen colours: black ground, blue sea, green land, light blue rim, yellow labels.
const C = { ground: "#000000", sea: "#0A1E5A", seaN: "#040C28", land: "#46DC6E", edge: "#1E8246", landN: "#1F6A40", edgeN: "#134229", rim: "#5A96FF", city: "#F0C828", green: "#9BE15D", gray: "#FFFFFFB3", muted: "#FFFFFF9E" };

// Where the sun is overhead now: its declination and longitude, and that point as a unit vector.
function sun(ms) {
  const D = (ms / 1000 - 946728000) / 86400;
  const g = (357.529 + 0.98560028 * D) * RAD, L = (280.459 + 0.98564736 * D + 1.915 * Math.sin(g) + 0.020 * Math.sin(2 * g)) * RAD, e = (23.439 - 0.00000036 * D) * RAD;
  const ra = Math.atan2(Math.cos(e) * Math.sin(L), Math.cos(L)), dec = Math.asin(Math.sin(e) * Math.sin(L));
  let lon = ra - (18.697374558 + 24.06570982441908 * D) * 15 * RAD;
  lon = Math.atan2(Math.sin(lon), Math.cos(lon));
  return { dec, lon, x: Math.cos(dec) * Math.sin(lon), y: Math.sin(dec), z: Math.cos(dec) * Math.cos(lon) };
}
const vec = (lat, lon) => [Math.cos(lat) * Math.sin(lon), Math.sin(lat), Math.cos(lat) * Math.cos(lon)];
const daylit = (c, s) => { const [x, y, z] = vec(c.lat * RAD, c.lon * RAD); return x * s.x + y * s.y + z * s.z > 0; };

// The ball as an n x n grid of dots, drawn as the handheld draws it: sea, land, the night side darker, a rim, the 2 cities.
function ball(n, s) {
  const sl = Math.sin(VIEW.lon), cl = Math.cos(VIEW.lon), sp = Math.sin(VIEW.lat), cp = Math.cos(VIEW.lat), data = new Array(n * n).fill(null), rim = (1 - 2.2 / n) ** 2;
  for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
    const u = (2 * i + 1) / n - 1, v = 1 - (2 * j + 1) / n, r2 = u * u + v * v;
    if (r2 > 1) continue;
    if (r2 > rim) { data[j * n + i] = C.rim; continue; }
    const w = Math.sqrt(1 - r2), y = v * cp + w * sp, z1 = -v * sp + w * cp, x = u * cl + z1 * sl, z = -u * sl + z1 * cl;
    const night = x * s.x + y * s.y + z * s.z < 0, limb = w < 0.45;
    data[j * n + i] = isLand(Math.asin(y), Math.atan2(x, z)) ? (night ? (limb ? C.edgeN : C.landN) : (limb ? C.edge : C.land)) : (night ? C.seaN : C.sea);
  }
  for (const c of CITIES) {
    const [x, y, z] = vec(c.lat * RAD, c.lon * RAD), z1 = x * sl + z * cl, px = x * cl - z * sl, py = y * cp - z1 * sp;
    if (y * sp + z1 * cp > 0.05) data[Math.min(n - 1, Math.floor((1 - py) / 2 * n)) * n + Math.min(n - 1, Math.floor((px + 1) / 2 * n))] = C.city;
  }
  return data;
}

// Sunrise and sunset today in a city's own time (sun 0.833 degrees below the horizon), with the length of daylight.
function sunTimes(c, now, hours) {
  const p = {}; for (const { type, value } of new Intl.DateTimeFormat("en-US", { timeZone: c.zone, year: "numeric", month: "numeric", day: "numeric" }).formatToParts(new Date(now))) p[type] = +value;
  let noon = Date.UTC(p.year, p.month - 1, p.day, 12) - c.lon / 15 * 3600000;
  const s0 = sun(noon), dl = Math.atan2(Math.sin(s0.lon - c.lon * RAD), Math.cos(s0.lon - c.lon * RAD));
  noon += dl / RAD / 15 * 3600000;
  const s = sun(noon), phi = c.lat * RAD, cw = (Math.sin(-0.833 * RAD) - Math.sin(phi) * Math.sin(s.dec)) / (Math.cos(phi) * Math.cos(s.dec));
  if (cw <= -1 || cw >= 1) return null;
  const half = Math.acos(cw) / RAD / 15 * 3600000, f = new Intl.DateTimeFormat("en-GB", { timeZone: c.zone, hour: "2-digit", minute: "2-digit", hour12: hours === 12 });
  const len = Math.round(2 * half / 60000);
  return { rise: f.format(new Date(noon - half)), set: f.format(new Date(noon + half)), day: Math.floor(len / 60) + "h " + String(len % 60).padStart(2, "0") + "m" };
}
const deg = (a, pos, neg) => Math.round(Math.abs(a / RAD)) + "°" + (a >= 0 ? pos : neg);

widget = {
  layout: 2,
  initialState: {},
  refreshMinutes: 60,
  // The night side moves 15 degrees an hour: a picture every 30 minutes for the next 3 hours.
  timeline(ctx) { return Array.from({ length: 6 }, (_, k) => ({ at: ctx.now + (k + 1) * 1800000, state: {} })); },
  render(ctx) {
    const f = ctx.family, W = ctx.width, H = ctx.height, s = sun(ctx.now), LEFT = { maxWidth: "infinity", frameAlign: "leading" };
    const root = { containerBackground: { linear: [C.ground, C.ground] }, tint: C.city, color: "#FFFFFF", lineGap: 3, padding: 4, maxWidth: "infinity", maxHeight: "infinity", spacing: 0 };
    const t = (str, font, weight, color, o = {}) => Text(String(str), { font, weight, color, lineLimit: 1, ...o });
    const clock = (c, font, weight = "bold") => Text("00:00", { liveClock: c.zone, font, weight, color: C.city, lineLimit: 1, minScale: 0.7, fixedSize: true });
    const said = CITIES.map(c => c.name + (daylit(c, s) ? " day" : " night")).join(", ");
    const globe = (n, size) => Link(APP, Dots({ data: ball(n, s), columns: n, gap: 0.22, shape: "circle", width: size, height: size, label: "Earth with the night side shaded: " + said }));
    const line = (c, font) => HStack({ spacing: 6 }, t(c.id, font, "semibold", C.city, { width: font * 2.4, frameAlign: "leading" }), clock(c, font, "regular"));
    const sunAt = "Sun over " + deg(s.dec, "N", "S") + " " + deg(s.lon, "E", "W");

    if (f === "small") return VStack({ ...root, spacing: 6 },
      globe(20, 78),
      VStack({ align: "leading", spacing: 4, ...LEFT }, line(CITIES[0], 13), line(CITIES[1], 13)));

    if (f === "medium") return HStack({ ...root, spacing: 16 },
      globe(28, 122),
      VStack({ align: "leading", spacing: 12, ...LEFT }, CITIES.map(c => VStack({ align: "leading", spacing: 2 },
        t(c.name + " · " + (daylit(c, s) ? "day" : "night"), 15, "regular", C.gray), clock(c, 28)))));

    // Large: the handheld's screen. Title and clocks on top, the ball, the point under the sun at the bottom.
    const head = HStack({ height: 44, ...LEFT, align: "top" }, t("Globe", 20, "bold", C.green, LEFT),
      VStack({ align: "trailing", spacing: 6 }, line(CITIES[0], 15), line(CITIES[1], 15)));
    const foot = t(sunAt, 15, "regular", C.green, { height: 20, ...LEFT });
    if (f === "large") return VStack({ ...root, spacing: 8 }, head, globe(40, Math.min(W - 40, H - 40 - 44 - 20 - 16)), foot);

    // Extra large adds today's sunrise, sunset and daylight for both cities.
    const cols = (a, b, c, d, font, weight, color) => HStack({ spacing: 6, ...LEFT }, t(a, font, "semibold", C.city, { width: 62, frameAlign: "leading" }), ...[b, c, d].map((v, k) => t(v, font, weight, color, { monospacedDigit: true, frameAlign: "leading", ...(k < 2 ? { width: 78 } : { maxWidth: "infinity" }) })));
    const days = VStack({ align: "leading", spacing: 6, ...LEFT }, t("Daylight today", 15, "semibold", C.green, { height: 20 }), cols("", "Sunrise", "Sunset", "Daylight", 13, "regular", C.gray),
      CITIES.map(c => { const x = sunTimes(c, ctx.now, ctx.units.hours); return cols(c.name, x ? x.rise : "–", x ? x.set : "–", x ? x.day : "–", 15, "regular", "#FFFFFF"); }));
    return VStack({ ...root, spacing: 8 }, head, globe(44, Math.min(W - 40, H - 40 - 44 - 20 - 98 - 40)), foot, Spacer({ minLength: 8 }), days);
  },
};
