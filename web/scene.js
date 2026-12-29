// The animated network at the top of the home page. It is an illustration: the details on the
// cards come from the fake demo data. All movement is CSS, and styles.css holds the timing.
const SCENE_LOOP = 10000;  // ms, the same as --loop in styles.css

function networkScene() {
  const line = (a, b, attributes) => h("svg:line", { x1: a[0], y1: a[1], x2: b[0], y2: b[1], ...attributes });
  const dot = ([cx, cy], r, attributes) => h("svg:circle", { cx, cy, r, ...attributes });
  const after = (seconds) => `--d:${seconds}s`;

  const points = [
    [30, 165], [300, 100], [395, 40], [560, 70], [575, 200], [300, 230], [40, 285], [200, 265],
    [330, 320], [565, 300], [305, 450], [185, 495], [430, 500], [250, 30], [20, 40], [580, 450],
    [120, 70], [470, 135], [75, 455], [520, 350],
  ];
  const edges = [
    [14, 16], [16, 13], [16, 1], [13, 2], [2, 17], [1, 17], [3, 17], [3, 4], [17, 4], [0, 16], [0, 6],
    [0, 7], [1, 5], [5, 17], [5, 7], [5, 8], [6, 7], [6, 18], [7, 8], [8, 9], [4, 9], [9, 19], [8, 10],
    [18, 11], [11, 10], [10, 12], [12, 19], [19, 15], [12, 15], [18, 10],
  ];

  // Dots that travel along a line: one for each complaint arriving at a detail.
  const packets = (to, froms, start) => froms.map((from, i) =>
    h("svg:circle", { cx: to[0], cy: to[1], r: 5, class: "packet",
      style: `--x1:${points[from][0]}px;--y1:${points[from][1]}px;--x2:${to[0]}px;--y2:${to[1]}px;${after(start + i * 0.25)}` }));

  const rings = (at, start) => [0, 0.5, 1].map((wait) =>
    dot(at, 13, { class: "ring", style: after(start + wait) }));

  // A flat card lying on the same tilted surface as the network. (x, y) is its centre.
  function card([x, y], start, { kind, value, note, tag, held }) {
    const text = (tx, ty, content, size, attributes) =>
      h("svg:text", { x: tx, y: ty, "font-size": size, fill: "#fff", ...attributes }, content);
    const face = (attributes) => h("svg:rect", { width: 180, height: 76, rx: 12, ...attributes });
    return h("svg:g", { transform: `translate(${x - 111} ${y + 26}) matrix(.866 -.5 .866 .5 0 0)` },
      h("svg:g", { class: "lift", style: after(start) },
        face({ x: -7, y: 7, fill: "#021f1c", opacity: 0.35 }),
        face({ fill: "#14524c", stroke: "#7fd1c4", "stroke-opacity": 0.6 }),
        face({ class: "flag", fill: held ? "#8a5300" : "#c0362c", stroke: "#fff", "stroke-opacity": 0.7 }),
        text(14, 23, kind, 12, { opacity: 0.75, "letter-spacing": 1 }),
        text(14, 46, value, 19, { "font-weight": 700 }),
        text(14, 66, note, 13, { opacity: 0.9 }),
        h("svg:g", { class: "flag" },
          h("svg:rect", { x: 100, y: -12, width: 72, height: 24, rx: 12, fill: "#fff" }),
          text(136, 4.5, tag, 12, { "text-anchor": "middle", "font-weight": 800, fill: held ? "#8a5300" : "#b42318" }))));
  }

  const phone = points[16], upi = points[17], second = points[18], shop = points[19];
  const ring = [phone, points[1], upi, points[5], points[7], points[6], second];

  return h("figure", { class: "scene", style: `--elapsed:${Math.round(performance.now() % SCENE_LOOP)}ms` },
    h("svg:svg", { viewBox: "0 0 600 520", role: "img",
      "aria-label": "Animation: complaints arrive, a shared phone number and two UPI IDs light up as one network, and a shop's UPI ID is held instead of linked." },
      edges.map(([a, b]) => line(points[a], points[b], { class: "wire" })),
      h("svg:polyline", { class: "trail", points: ring.join(" "), pathLength: 100, style: after(4.2) }),
      points.slice(0, 16).map((p) => dot(p, 7, { class: "node" })),
      [[phone, 1.8], [upi, 2.6], [second, 3.4], [shop, 6.4]].map(([p, start], i) => [
        i < 3 && rings(p, start),
        dot(p, 9, { class: "node" }),
        dot(p, 9, { class: "node flag " + (i < 3 ? "hot" : "wait"), style: after(start) }),
      ]).flat(2),
      card([175, 162], 1.8, { kind: "PHONE", value: "•••• 4323", note: "in 11 complaints", tag: "SHARED" }),
      card([432, 250], 2.6, { kind: "UPI ID", value: "rahul.390@…", note: "in 7 complaints", tag: "SHARED" }),
      card([180, 378], 3.4, { kind: "UPI ID", value: "amit821@…", note: "in 6 complaints", tag: "SHARED" }),
      card([432, 422], 6.4, { kind: "SHOP UPI ID", value: "citymart…", note: "common shop", tag: "HELD", held: true }),
      packets(phone, [14, 13, 0], 0.2), packets(upi, [2, 3, 4], 1), packets(second, [6, 11, 10], 1.8),
      packets(shop, [9, 15, 12], 4.8)),
    h("figcaption", {},
      h("span", { style: after(0) }, "1 · Complaints arrive"),
      h("span", { style: after(3.3) }, "2 · Shared details connect"),
      h("span", { style: after(6.6) }, "3 · A common shop is held"),
      h("small", {}, "Illustration using fake demo data")));
}
