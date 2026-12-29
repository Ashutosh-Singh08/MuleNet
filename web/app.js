const API = (window.API_BASE || "").replace(/\/+$/, "");
const page = document.getElementById("page");
const statusBox = document.getElementById("status");

const EXAMPLE = [
  "Caller said my KYC expired. I paid Rs 4,999 to UPI ID kyc.help91@ybl. His number was 98765 43210.",
  "Mujhe police ban kar call aaya +91-9876543210 se. Maine Rs 20000 account number 4455 6677 8899 mein bheje.",
  "Part time job scam. I transferred ₹7,500 to A/c no. 445566778899. My number is 9123456780.",
  "Electricity bill message. Maine Rs 1200 is UPI par bheje: bijli.office@paytm.",
  "I lost Rs 15000 in a trading group, sent to KYC.HELP91@YBL.",
].join("\n");

const state = {
  input: {},            // {} = demo data, {csv} or {complaints} = the visitor's own
  rules: { use_roles: true, hold_common: true, split: false },
  genuine: [], approved: [],
  data: null, demo: null, accuracy: null,
  group: 0, item: null, complaint: null, tour: 0,
  draft: "",
  message: "", report: null,  // the "Check a message" page
};

async function api(path, body) {
  const options = body && {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  };
  // A sleeping free server can fail requests while it starts, so keep trying for a while.
  const deadline = Date.now() + (API ? 90_000 : 0);
  let response;
  for (;;) {
    response = await fetch(API + path, options).catch(() => null);
    const asleep = !response || [502, 503, 504].includes(response.status)
      || (response.ok && !response.headers.get("content-type")?.includes("json"));
    if (!asleep) break;
    if (Date.now() >= deadline) throw new Error("Could not reach the server. It may still be waking up.");
    await new Promise((resolve) => setTimeout(resolve, 4000));
  }
  if ([404, 405].includes(response.status) && !API) {
    throw new Error("No API found here. Set the Render address in web/config.js and deploy again.");
  }
  if (!response.ok) {
    const detail = (await response.json().catch(() => ({}))).detail;
    throw new Error(typeof detail === "string" ? detail : `The server could not do that (${response.status}).`);
  }
  return response.json();
}

// Shows progress, and explains the slow first request on a free server.
async function withStatus(work, retry) {
  const show = (...children) => statusBox.replaceChildren(h("div", {}, ...children));
  const quick = setTimeout(() => show(h("span", { class: "loading" }, "Working…")), 300);
  const slow = setTimeout(() => show(h("span", { class: "loading" },
    "Waking up the server. On a free plan the first request can take about a minute.")), 5000);
  try {
    const value = await work();
    statusBox.replaceChildren();
    return value;
  } catch (error) {
    show(h("span", { class: "error" }, error.message),
      retry && h("button", { class: "btn small", onclick: retry }, "Try again"));
    return null;
  } finally {
    clearTimeout(quick);
    clearTimeout(slow);
  }
}

let latest = 0;

// Analyse `input` with the given decisions. State changes only if it works.
async function load(changes = {}) {
  const next = { input: state.input, rules: state.rules, genuine: state.genuine, approved: state.approved, ...changes };
  const ticket = ++latest;
  const data = await withStatus(
    () => api("/api/analyse", { ...next.input, ...next.rules, genuine: next.genuine, approved: next.approved }),
    () => load(changes));
  if (ticket !== latest) return false;
  if (!data) {
    if (route() !== "#check") render();  // puts controls back the way they were
    return false;
  }
  const selected = state.data?.groups[state.group]?.complaints[0];
  Object.assign(state, next, { data });
  if (data.demo && !next.genuine.length && !next.approved.length && Object.values(next.rules).join() === "true,true,false") {
    state.demo = data;
  }
  // Stay on the same group if it still exists.
  state.group = Math.max(0, data.groups.findIndex((g) => g.complaints.includes(selected)));
  state.item = null;
  state.complaint = null;
  if (route() !== "#check") render();
  return true;
}

const go = (route) => { if (location.hash === route) render(); else location.hash = route; };
const sameItem = (a, b) => a && b && a.kind === b.kind && a.value === b.value;
const rupees = (n) => "₹" + n.toLocaleString("en-IN");
const byId = () => new Map(state.data.complaints.map((c) => [c.id, c]));
const itemName = (item) => `${KINDS[item.kind]}: ${item.value}`;

function complaintCard(complaint) {
  return h("article", { class: "complaint" },
    h("header", {}, [complaint.id, complaint.state, complaint.date].filter(Boolean).join(" · ")),
    complaint.segments.map(([text, kind, role]) => {
      if (!kind) return text;
      const ignored = role !== "suspect";
      return [h("mark", { class: ignored ? "ignored" : `kind-${kind}`, title: KINDS[kind] }, text),
        ignored && h("span", { class: "tag" }, ` (${role === "own" ? "victim's own" : "official"}, not linked)`)];
    }).flat());
}

/* ---------- home ---------- */

function home() {
  const figures = h("div", { class: "figures" });
  const holder = h("div", {}, h("p", { class: "muted" }, "Loading the demo…"));
  const button = h("button", { class: "btn primary small", disabled: true }, "Connect the dots");

  if (state.demo) {
    const data = state.demo, picture = dotsPicture(data);
    let connected = false;
    button.disabled = false;
    button.onclick = () => {
      connected = !connected;
      picture.connect(connected);
      button.textContent = connected ? "Scatter again" : "Connect the dots";
      showFigures(connected);
    };
    holder.replaceChildren(picture.svg);
    const largest = data.groups[0];
    const showFigures = (on) => figures.replaceChildren(...[
      [data.groups.length, "linked groups"],
      [largest?.complaints.length ?? 0, "complaints in the largest"],
      [largest?.states.length ?? 0, "states it spans"],
      [rupees(largest?.amount ?? 0), "mentioned in those complaints"],
    ].map(([value, label]) => h("div", {}, h("b", {}, on ? value : "?"), h("span", {}, label))));
    showFigures(false);
  }

  const step = (n, title, text) => h("div", { class: "card step" }, h("b", {}, n), h("h3", {}, title), h("p", {}, text));
  const card = (title, text) => h("div", { class: "card" }, h("h3", {}, title), h("p", {}, text));
  return [
    h("div", { class: "hero" },
      h("div", {},
        h("span", { class: "chip" }, "India cyber fraud · Prototype"),
        h("h1", {}, "Separate complaints. ", h("em", {}, "One network.")),
        h("p", { class: "lead" }, "When stolen money moves through mule accounts, each victim reports only their own piece. MuleNet connects complaints that share a UPI ID, phone number or bank account, and shows the evidence for every link."),
        h("div", { class: "actions" },
          h("a", { class: "btn primary", href: "#investigate" }, "Open the live demo →"),
          h("a", { class: "btn", href: "#check" }, "Got a suspicious message?")),
        h("p", { class: "small muted" }, "All demo complaints are fake. A link is a lead for a person to check, not proof that anyone is guilty.")),
      networkScene()),
    h("section", { class: "try-dots" },
      h("div", {},
        h("h2", {}, "See it happen with 200 complaints"),
        h("p", { class: "muted" }, "Each grey dot is one fake complaint. Press the button and the ones that share a UPI ID, phone number or bank account move together.")),
      h("div", { class: "card" },
        h("div", { class: "row-between" },
          h("div", {}, h("div", { class: "small muted" }, "Demo · fake data"),
            h("strong", {}, `${state.demo?.complaints.length ?? 200} complaints`)),
          button),
        holder, figures)),
    h("section", {}, h("h2", {}, "How it works"),
      h("div", { class: "grid four" },
        step("01", "Read complaints", "Free text in English or Hinglish, the way victims actually write it."),
        step("02", "Pull out the clues", "Finds UPI IDs, phone numbers and bank accounts, however they are spelled."),
        step("03", "Connect the dots", "Builds a graph. Complaints that share a clue fall into the same group."),
        step("04", "Check the evidence", "Open any link, read the source text, and reject it if it is wrong."))),
    h("section", {}, h("h2", {}, "Built to avoid false accusations"),
      h("div", { class: "grid three" },
        card("Not every number is a suspect", "A victim's own number and a bank's official helpline are read but never linked."),
        card("Common items are held", "A shop's UPI ID mentioned by many unrelated people is set aside for review."),
        card("A person decides", "Mark any item as genuine and the network is rebuilt without it. Names are never used to link."))),
  ];
}

/* ---------- investigate ---------- */

function tour() {
  const groups = state.data.groups;
  const suspect = groups.findIndex((g) => g.complaints.length <= 3);
  const steps = [
    ["1 · The big ring", "Complaints that looked separate turn out to share UPI IDs, phones and accounts.",
      () => { state.group = 0; state.item = null; }],
    ["2 · The evidence", "Every link can be traced to the victim's own words, highlighted on the right.",
      () => { state.group = 0; state.item = groups[0]?.items[0] ?? null; }],
    ["3 · The held shop", "A shop's UPI ID appears in many complaints. Linking on it would merge unrelated cases, so it is held.",
      () => go("#review")],
    ["4 · A false link", suspect < 0 ? "The false link has been removed. Undo it on the Review page to see it again."
      : "Read these complaints: unrelated victims mention the same delivery person. Click “Mark as genuine” to remove the link.",
      () => { if (suspect >= 0) { state.group = suspect; state.item = groups[suspect].items[0]; } }],
  ];
  return h("div", { class: "tour" },
    h("strong", {}, "Guided demo"),
    h("div", { class: "steps" }, steps.map(([label, , run], i) =>
      h("button", { class: "btn small" + (state.tour === i + 1 ? " active" : ""),
        onclick: () => { state.tour = i + 1; state.complaint = null; run(); render(); } }, label))),
    state.tour ? h("p", {}, steps[state.tour - 1][1]) : null);
}

function download(group) {
  const complaints = byId();
  // A leading quote stops spreadsheet programs running complaint text as a formula.
  const cell = (v) => `"${(/^[=+\-@\t\r]/.test(v) ? "'" + v : v).replaceAll('"', '""')}"`;
  const rows = [["complaint", "date", "state", "shares", "text"], ...group.complaints.map((id) => {
    const c = complaints.get(id);
    return [id, c.date, c.state, group.items.filter((i) => i.complaints.includes(id)).map(itemName).join("; "), c.text];
  })];
  const blob = new Blob(["\ufeff" + rows.map((r) => r.map(cell).join(",")).join("\r\n")], { type: "text/csv" });
  const link = h("a", { href: URL.createObjectURL(blob), download: `${group.id}-report.csv` });
  link.click();
  URL.revokeObjectURL(link.href);
}

function evidence(group) {
  const complaints = byId();
  const shown = state.complaint ? [state.complaint] : state.item
    ? group.items.find((i) => sameItem(i, state.item))?.complaints ?? group.complaints
    : group.complaints;
  const pick = (item) => { state.item = sameItem(state.item, item) ? null : item; state.complaint = null; render(); };
  return h("div", { class: "card" },
    h("div", { class: "row-between" },
      h("h3", {}, `Evidence · ${group.id}`),
      h("button", { class: "btn small", onclick: () => download(group) }, "Download CSV")),
    h("p", { class: "small muted" }, `${group.complaints.length} complaints`,
      group.amount ? ` · ${rupees(group.amount)} mentioned` : "",
      group.states.length ? ` · ${group.states.join(", ")}` : ""),
    group.weak.map((w) => h("p", { class: "warn" },
      `Check ${itemName(w)}. Without it this group splits into parts of ${w.parts.join(", ")} complaints.`)),
    h("div", { class: "items" }, group.items.map((item) =>
      h("button", { class: `item kind-${item.kind}` + (sameItem(item, state.item) ? " active" : ""), onclick: () => pick(item) },
        `${item.value} · ${item.count}`))),
    state.item && h("button", { class: "btn small",
      onclick: () => load({ genuine: [...state.genuine, { kind: state.item.kind, value: state.item.value }] }) },
      `Mark as genuine: stop linking on ${state.item.value}`),
    state.complaint && h("button", { class: "btn small", onclick: () => { state.complaint = null; render(); } },
      "Show all complaints in this group"),
    h("div", { class: "evidence" }, shown.map((id) => complaintCard(complaints.get(id)))));
}

function sourceHeader(title) {
  const own = !state.data.demo;
  return h("div", { class: "page-head" },
    h("div", {},
      h("span", { class: "chip" }, own ? "Your data" : "Demo · fake data"),
      h("h2", {}, title)),
    own && h("button", { class: "btn small",
      onclick: () => { state.tour = 0; load({ input: {}, genuine: [], approved: [] }); } }, "Back to demo data"));
}

function investigate() {
  const { data, rules } = state;
  const group = data.groups[state.group];
  const stat = (value, label) => h("div", { class: "card" }, h("b", {}, value), h("span", {}, label));
  const rule = (key, label) => h("label", {},
    h("input", { type: "checkbox", checked: rules[key], onchange: (e) => load({ rules: { ...rules, [key]: e.target.checked } }) }),
    label);
  const pick = (node) => {
    if (node.kind === "complaint") { state.complaint = node.value; state.item = null; }
    else { state.item = { kind: node.kind, value: node.value }; state.complaint = null; }
    render();
  };

  return [
    sourceHeader("Investigate the network"),
    data.demo && tour(),
    h("div", { class: "stats" },
      stat(data.complaints.length, "Complaints"),
      stat(data.groups.length, "Linked groups"),
      stat(data.groups[0]?.complaints.length ?? 0, "Complaints in largest group"),
      stat(data.held.length, "Items held for review")),
    h("div", { class: "workspace" },
      h("div", { class: "card" },
        h("h3", {}, "Groups"),
        h("div", { class: "groups" }, data.groups.map((g, i) =>
          h("button", { class: "group" + (i === state.group ? " active" : ""),
            onclick: () => { state.group = i; state.item = state.complaint = null; render(); } },
            h("strong", {}, `${g.id} · ${g.complaints.length} complaints`),
            h("small", {}, g.states.length ? `${g.states.length} state${g.states.length > 1 ? "s" : ""}` : `${g.items.length} shared items`)))),
        h("div", { class: "rules" }, h("strong", {}, "Linking rules"),
          rule("use_roles", "Skip own numbers and official helplines"),
          rule("hold_common", "Hold common items nothing else supports"),
          rule("split", "Split loose groups (Louvain)"))),
      group ? h("div", { class: "card graph" },
        groupPicture(group, state.complaint ? { kind: "complaint", value: state.complaint } : state.item, pick),
        h("div", { class: "legend" }, ["complaint", "upi", "phone", "account"].map((k) =>
          h("span", {}, h("i", { style: `background:${COLOURS[k]}` }), KINDS[k] ?? "Complaint"))),
        h("p", { class: "small muted" }, "Click any dot to see its evidence."))
        : h("div", { class: "card" }, h("p", {}, "No two complaints share a UPI ID, phone number or bank account.")),
      group && evidence(group)),
  ];
}

/* ---------- review ---------- */

function review() {
  const complaints = byId();
  const without = (list, item) => list.filter((i) => !sameItem(i, item));
  const decisions = [
    ...state.genuine.map((item) => [`Marked genuine: ${itemName(item)}`, () => load({ genuine: without(state.genuine, item) })]),
    ...state.approved.map((item) => [`Approved for linking: ${itemName(item)}`, () => load({ approved: without(state.approved, item) })]),
  ];
  return [
    sourceHeader("Items held for review"),
    h("p", { class: "muted" }, "Many complaints mention these, but those complaints have little else in common. It may be a real shop or service. It may also be a mule that is the only clue, so read before deciding."),
    h("div", { class: "stack", style: "margin-top:16px" },
      !state.data.held.length && h("div", { class: "card" }, "Nothing is held right now."),
      state.data.held.map((item) => h("div", { class: "card" },
        h("div", { class: "row-between" },
          h("h3", {}, `${itemName(item)} · in ${item.complaints.length} complaints`),
          h("button", { class: "btn small",
            onclick: () => load({ approved: [...state.approved, { kind: item.kind, value: item.value }] }) }, "Link on it anyway")),
        h("div", { class: "evidence", style: "max-height:300px" }, item.complaints.map((id) => complaintCard(complaints.get(id)))))),
      decisions.length > 0 && h("div", { class: "card stack" }, h("h3", {}, "Your decisions"),
        decisions.map(([text, undo]) => h("div", { class: "row-between" }, h("span", {}, text),
          h("button", { class: "btn small", onclick: undo }, "Undo"))),
        h("p", { class: "small muted" }, "Decisions last until you reload the page."))),
  ];
}

/* ---------- accuracy ---------- */

function accuracy() {
  const bar = (value) => h("div", { class: "bar" },
    h("div", {}, h("i", { style: `width:${value * 100}%` })), h("span", {}, `${(value * 100).toFixed(1)}%`));
  const head = h("div", { class: "page-head" }, h("div", {},
    h("span", { class: "chip" }, "Measured on fake data"), h("h2", {}, "How accurate is the linking?")));
  if (!state.accuracy) return [head, h("p", { class: "muted" }, "Running 20 test datasets…")];
  return [
    head,
    h("div", { class: "card table" }, h("table", {},
      h("thead", {}, h("tr", {}, ["Method", "Links that are correct", "Real links found", "Unrelated complaints pulled in"].map((t) => h("th", {}, t)))),
      h("tbody", {}, state.accuracy.map((row) => h("tr", { class: row.Setup.includes("default)") ? "chosen" : null },
        h("td", {}, row.Setup), h("td", {}, bar(row.correct_links)), h("td", {}, bar(row.links_found)),
        h("td", {}, row.lone_wrongly_linked.toFixed(1))))))),
    h("p", { class: "muted", style: "margin:14px 0" }, "Averages over 20 datasets of 200 complaints. A “link” is a pair of complaints placed in the same group. The highlighted row is what the demo uses."),
    h("p", { class: "warn" }, "The same project wrote both the fake complaints and the rules that read them. These scores show the safeguards work as designed, not how accurate it would be on real complaints."),
  ];
}

/* ---------- try your own ---------- */

function tryOwn() {
  const box = h("textarea", { "aria-label": "Complaints, one per line",
    placeholder: "Paste one complaint per line…", oninput: (e) => { state.draft = e.target.value; } });
  box.value = state.draft;
  const run = async (input) => {
    state.tour = 0;
    if (await load({ input, genuine: [], approved: [] })) go("#investigate");
  };
  const fail = (message) => statusBox.replaceChildren(h("div", {}, h("span", { class: "error" }, message)));
  const file = h("input", { type: "file", accept: ".csv,text/csv", "aria-label": "CSV file",
    onchange: async () => {
      const chosen = file.files[0];
      if (!chosen) return;
      if (chosen.size > 1_000_000) return fail("Please choose a file under 1 MB.");
      await run({ csv: await chosen.text() });
      file.value = "";
    } });
  return [
    h("div", { class: "page-head" }, h("div", {},
      h("span", { class: "chip" }, "Your data"), h("h2", {}, "Try your own complaints"))),
    h("p", { class: "warn", style: "margin-bottom:16px" },
      "Use fake or anonymised text only. It is sent to the server to be analysed and is not saved."),
    h("div", { class: "two" },
      h("div", { class: "card stack" }, h("h3", {}, "Paste complaints"), box,
        h("div", { class: "actions", style: "margin:0" },
          h("button", { class: "btn primary", onclick: () => {
            const lines = state.draft.split("\n").map((l) => l.trim()).filter(Boolean);
            if (!lines.length) return fail("Paste at least one complaint first.");
            run({ complaints: lines.map((text, i) => ({ id: `P${String(i + 1).padStart(3, "0")}`, text })) });
          } }, "Connect the dots"),
          h("button", { class: "btn", onclick: () => { state.draft = box.value = EXAMPLE; } }, "Fill in an example"))),
      h("div", { class: "card stack" }, h("h3", {}, "Or upload a CSV"),
        h("p", { class: "small muted" }, "Needs a column called text. The columns id, date and state are optional. Up to 500 complaints."),
        file)),
  ];
}

/* ---------- check a message ---------- */

const SAMPLES = [
  ["Electricity bill", "Dear customer, your electricity will be disconnected tonight at 9.30 pm. Install this app and pay Rs 10 to update your bill."],
  ["Police video call", "A man on a video call said he is a CBI officer. He says I am under digital arrest and must send money today. He told me not to end the call."],
  ["Known UPI ID", "I paid Rs 4,000 to rahul.390@okhdfcbank after a caller said my KYC had expired and my account would be blocked."],
  ["Normal bank SMS", "Your OTP for login is 482913. Do not share it with anyone."],
];
const LEVELS = {
  high: ["High risk", "Stop. This has strong signs of fraud."],
  medium: ["Medium risk", "Be careful. Check before you act."],
  low: ["No clear warning signs", "We did not find the usual tricks. That is not a guarantee."],
};
let latestCheck = 0;

async function runCheck() {
  const ticket = ++latestCheck;
  const text = state.message.trim();
  if (!text) {
    statusBox.replaceChildren(h("div", {}, h("span", { class: "error" }, "Type or paste a message first.")));
    return;
  }
  const report = await withStatus(() => api("/api/check", { text }), runCheck);
  if (!report || ticket !== latestCheck || text !== state.message.trim()) return;
  state.report = report;
  if (route() !== "#check") return;
  render();
  page.querySelector(".report").scrollIntoView({ behavior: "smooth", block: "nearest" });
}

// Opens the linked group behind a match, when the demo data is the one on screen.
function showMatch(match) {
  state.group = state.data.groups.findIndex((g) => g.complaints.includes(match.complaints[0]));
  state.item = { kind: match.kind, value: match.value };
  state.complaint = null;
  state.tour = 0;
  go("#investigate");
}

function reportCard() {
  const report = state.report;
  if (!report) {
    return h("div", { class: "card report" }, h("h3", {}, "Your result"),
      h("p", { class: "muted" }, "You will see the risk level, the words that raised it, the kind of scam and what to do next."));
  }
  const [title, summary] = LEVELS[report.level];
  const inGroup = (m) => state.data?.demo && state.data.groups.some((g) => g.complaints.includes(m.complaints[0]));
  return h("div", { class: "card report stack" },
    h("div", { class: `verdict ${report.level}` }, h("strong", {}, title), h("span", {}, summary)),
    report.hindi_script && h("p", { class: "warn" }, "Hindi script cannot be read yet. Please type it in English or Hinglish."),
    report.scam && h("div", {}, h("h3", {}, `Looks like: ${report.scam.name}`), h("p", { class: "muted" }, report.scam.how)),
    report.reasons.length > 0 && h("div", {}, h("h3", {}, "Why"),
      h("ul", { class: "reasons" }, report.reasons.map((r) =>
        h("li", {}, h("strong", {}, r.title), h("q", {}, r.quote), h("span", { class: "muted" }, r.why))))),
    report.matches.map((m) => h("div", { class: "warn" },
      h("div", {}, `${m.value} is in ${m.complaints.length} complaint${m.complaints.length > 1 ? "s" : ""} in our fake demo data`
        + (m.common ? ", but looks like a common shop or service, so it is not counted." : ".")),
      !m.common && inGroup(m) && h("button", { class: "btn small", onclick: () => showMatch(m) }, "See the linked complaints"))),
    h("div", {}, h("h3", {}, "What to do now"), h("ol", {}, report.actions.map((step) => h("li", {}, step)))));
}

function checkMessage() {
  // Editing the text removes the old result, so it is never read as the new one.
  const edit = (value) => {
    state.message = value;
    if (!state.report) return;
    state.report = null;
    page.querySelector(".report").replaceWith(reportCard());
  };
  const box = h("textarea", { "aria-label": "Message or situation", maxlength: "2000",
    placeholder: "Paste the message, or tell us what happened. Example: Someone called and asked for my OTP…",
    oninput: (e) => edit(e.target.value) });
  box.value = state.message;
  return [
    h("div", { class: "page-head" }, h("div", {},
      h("span", { class: "chip" }, "For everyone"), h("h2", {}, "Check before you pay"))),
    h("p", { class: "warn", style: "margin-bottom:16px" },
      "Remove OTPs, PINs, passwords and card numbers first. Your text is sent to our server to be checked and is not saved."),
    h("div", { class: "check" },
      h("div", { class: "card stack" }, h("h3", {}, "Message or situation"), box,
        h("button", { class: "btn primary", onclick: runCheck }, "Check it"),
        h("div", {}, h("div", { class: "small muted" }, "Or try an example"),
          h("div", { class: "actions", style: "margin:8px 0 0;gap:8px" }, SAMPLES.map(([label, text]) =>
            h("button", { class: "btn small", onclick: () => { edit(text); box.value = text; runCheck(); } }, label)))),
        h("p", { class: "small muted" }, "Works with English and Hinglish. It uses fixed rules, so new scams can slip through.")),
      reportCard()),
  ];
}

/* ---------- routing ---------- */

const PAGES = { "#home": home, "#check": checkMessage, "#investigate": investigate, "#review": review, "#accuracy": accuracy, "#try": tryOwn };
const route = () => (PAGES[location.hash] ? location.hash : "#home");

function render() {
  const current = route();
  for (const link of document.querySelectorAll("nav a")) {
    link.classList.toggle("active", link.getAttribute("href") === current);
  }
  const needsData = current === "#investigate" || current === "#review";
  // Redrawing replaces the page, so remember how far the group list was scrolled.
  const scrolled = page.querySelector(".groups")?.scrollTop ?? 0;
  page.replaceChildren(...(needsData && !state.data
    ? [h("p", { class: "muted" }, "Loading the demo…")]
    : [PAGES[current]()].flat().filter(Boolean)));
  const list = page.querySelector(".groups");
  if (list) list.scrollTop = scrolled;
}

async function loadAccuracy() {
  if (route() !== "#accuracy" || state.accuracy) return;
  const rows = await withStatus(() => api("/api/accuracy"), loadAccuracy);
  if (rows) { state.accuracy = rows; render(); }
}

window.addEventListener("hashchange", () => {
  statusBox.replaceChildren();
  render();
  window.scrollTo(0, 0);
  loadAccuracy();
});

render();
load().then(loadAccuracy);
