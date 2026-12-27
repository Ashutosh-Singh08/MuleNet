// Small DOM helpers and the two SVG pictures. All text goes in as text nodes, never as HTML.
const KINDS = { upi: "UPI ID", phone: "Phone", account: "Bank account" };
const COLOURS = { complaint: "#929b9d", upi: "#d9622b", phone: "#2563c9", account: "#7c4dbb" };

function h(tag, attributes = {}, ...children) {
  const element = tag.startsWith("svg:")
    ? document.createElementNS("http://www.w3.org/2000/svg", tag.slice(4))
    : document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) {
    if (value === false || value == null) continue;
    if (name.startsWith("on")) element.addEventListener(name.slice(2), value);
    else element.setAttribute(name, value === true ? "" : value);
  }
  element.append(...children.flat().filter((c) => c !== false && c != null));
  return element;
}

const radius = (node) => (node.kind === "complaint" ? 6 : 9 + Math.min(node.count, 16) * 0.7);

// One group. `selected` is {kind, value} or null; clicking a node calls onPick.
function groupPicture(group, selected, onPick) {
  const W = 800, H = 540;
  const at = (node) => [45 + node.x * (W - 90), 35 + node.y * (H - 75)];
  const picked = group.nodes.findIndex((n) => selected && n.kind === selected.kind && n.value === selected.value);
  const near = new Set([picked]);
  for (const [a, b] of group.edges) {
    if (a === picked) near.add(b);
    if (b === picked) near.add(a);
  }
  const dim = (i) => (picked >= 0 && !near.has(i) ? " dim" : "");

  const lines = group.edges.map(([a, b]) => {
    const [x1, y1] = at(group.nodes[a]), [x2, y2] = at(group.nodes[b]);
    const faded = picked >= 0 && a !== picked && b !== picked ? "dim" : "";
    return h("svg:line", { x1, y1, x2, y2, stroke: "#cfcbc1", "stroke-width": 1.4, class: faded });
  });
  const dots = group.nodes.map((node, i) => {
    const [cx, cy] = at(node);
    const name = node.kind === "complaint" ? node.value : `${KINDS[node.kind]}: ${node.value} (${node.count} complaints)`;
    return h("svg:circle", {
      cx, cy, r: radius(node), fill: COLOURS[node.kind], stroke: "#fff", "stroke-width": 2,
      class: "node" + dim(i), tabindex: 0, role: "button", "aria-label": name,
      onclick: () => onPick(node),
      onkeydown: (e) => { if (e.key === "Enter") onPick(node); },
    }, h("svg:title", {}, name));
  });
  // Label only the busiest identifiers so the picture stays readable.
  const labelled = group.nodes.map((n, i) => [n, i]).filter(([n]) => n.kind !== "complaint")
    .sort((a, b) => b[0].count - a[0].count).slice(0, 5);
  if (picked >= 0 && group.nodes[picked].kind !== "complaint") labelled.push([group.nodes[picked], picked]);
  const labels = labelled.map(([node, i]) => {
    const [x, y] = at(node);
    return h("svg:text", { x, y: y + radius(node) + 14, "text-anchor": "middle", class: dim(i).trim() }, node.value);
  });
  return h("svg:svg", { viewBox: `0 0 ${W} ${H}`, "aria-label": "Network of complaints and shared identifiers" },
    lines, dots, labels);
}

// The home page animation: loose dots that move into their linked groups.
function dotsPicture(data) {
  const W = 560, H = 340, columns = 20;
  const rows = Math.ceil(data.complaints.length / columns);
  const start = new Map(data.complaints.map((c, i) =>
    [c.id, [18 + (i % columns) * ((W - 36) / (columns - 1)), 16 + Math.floor(i / columns) * ((H - 32) / Math.max(rows - 1, 1))]]));

  // The largest group gets the left side; the others share the right in a grid.
  const boxes = data.groups.map((_, i) => {
    if (i === 0) return [0, 0, data.groups.length > 1 ? 310 : W, 265];
    const across = Math.ceil(Math.sqrt((data.groups.length - 1) / 2));
    const down = Math.ceil((data.groups.length - 1) / across);
    const w = 250 / across, hh = 265 / down;
    return [310 + ((i - 1) % across) * w, Math.floor((i - 1) / across) * hh, w, hh];
  });

  const moves = [], extras = [], linked = new Set();
  data.groups.forEach((group, g) => {
    const [bx, by, bw, bh] = boxes[g];
    const points = group.nodes.map((n) => [bx + 14 + n.x * (bw - 28), by + 14 + n.y * (bh - 28)]);
    for (const [a, b] of group.edges) {
      extras.push(h("svg:line", { x1: points[a][0], y1: points[a][1], x2: points[b][0], y2: points[b][1],
        stroke: "#bdb9ae", "stroke-width": 1, class: "fade", opacity: 0 }));
    }
    group.nodes.forEach((node, i) => {
      if (node.kind === "complaint") {
        linked.add(node.value);
        moves.push({ id: node.value, to: points[i], fill: g === 0 ? "#087f73" : "#4d8d86", opacity: 1 });
      } else {
        extras.push(h("svg:circle", { cx: points[i][0], cy: points[i][1], r: 3 + Math.min(node.count, 12) * 0.3,
          fill: COLOURS[node.kind], class: "fade", opacity: 0 }));
      }
    });
  });
  data.complaints.filter((c) => !linked.has(c.id)).forEach((c, i) => {
    moves.push({ id: c.id, to: [14 + (i % 40) * 13.6, 288 + Math.floor(i / 40) * 11], fill: "#c9c6bd", opacity: 0.7 });
  });

  const dots = new Map(data.complaints.map((c) => {
    const [x, y] = start.get(c.id);
    return [c.id, h("svg:circle", { r: 4, class: "dot", fill: COLOURS.complaint, style: `transform: translate(${x}px, ${y}px)` })];
  }));
  const svg = h("svg:svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `${data.complaints.length} complaints as dots` },
    extras, [...dots.values()]);

  function connect(on) {
    for (const move of moves) {
      const [x, y] = on ? move.to : start.get(move.id);
      const dot = dots.get(move.id);
      dot.style.transform = `translate(${x}px, ${y}px)`;
      dot.style.fill = on ? move.fill : COLOURS.complaint;
      dot.style.opacity = on ? move.opacity : 1;
    }
    for (const extra of extras) extra.setAttribute("opacity", on ? 1 : 0);
  }
  return { svg, connect };
}
