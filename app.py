"""Dashboard.  Run with:  streamlit run app.py"""
import html

import networkx as nx
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from mulenet.evaluate import compare, score
from mulenet.generate import generate
from mulenet.link import analyse, group_graph, shared_items, summarise, weak_points

COLOURS = {"complaint": "#8c96a8", "upi": "#e4572e", "phone": "#2e86de", "account": "#27a567"}
NAMES = {"complaint": "Complaint", "upi": "UPI ID", "phone": "Phone", "account": "Bank account"}


def label(node):
    return f"{NAMES[node[0]]}: {node[1]}"


def draw(graph, height=520):
    pos = nx.spring_layout(graph, seed=3, iterations=80)
    xs, ys = [], []
    for a, b in graph.edges:
        xs += [pos[a][0], pos[b][0], None]
        ys += [pos[a][1], pos[b][1], None]
    fig = go.Figure(go.Scatter(x=xs, y=ys, mode="lines", hoverinfo="skip", showlegend=False,
                               line={"width": 0.8, "color": "rgba(140,150,168,0.45)"}))
    for kind, colour in COLOURS.items():
        nodes = [n for n in graph if (n[0] if isinstance(n, tuple) else "complaint") == kind]
        if not nodes:
            continue
        fig.add_trace(go.Scatter(
            x=[pos[n][0] for n in nodes], y=[pos[n][1] for n in nodes], mode="markers",
            name=NAMES[kind], hoverinfo="text",
            text=[label(n) + f" ({graph.degree(n)} complaints)" if isinstance(n, tuple) else n
                  for n in nodes],
            marker={"color": colour,
                    "size": [8 if kind == "complaint" else 10 + min(graph.degree(n), 20)
                             for n in nodes]}))
    fig.update_layout(height=height, margin={"l": 0, "r": 0, "t": 0, "b": 0},
                      legend={"orientation": "h"}, xaxis={"visible": False},
                      yaxis={"visible": False})
    st.plotly_chart(fig, width="stretch")


def highlight(text, entities):
    out, last = [], 0
    for e in entities:
        colour = COLOURS[e.kind] if e.role == "suspect" else "#999999"
        note = "" if e.role == "suspect" else f" ({e.role}, not linked)"
        out.append(html.escape(text[last:e.start]))
        out.append(f"<mark style='background:{colour}33;border-bottom:2px solid {colour};"
                   f"color:inherit'>{html.escape(text[e.start:e.end])}</mark>{note}")
        last = e.end
    out.append(html.escape(text[last:]))
    return f"<div style='line-height:1.8'>{''.join(out)}</div>"


@st.cache_data
def demo_data(total, seed):
    return generate(total, seed)


@st.cache_data
def comparison():
    return compare()


def read_upload(file):
    frame = pd.read_csv(file, dtype=str).fillna("")
    frame.columns = [c.strip().lower() for c in frame.columns]
    if "text" not in frame:
        raise ValueError("The CSV needs a column called 'text'.")
    if "id" not in frame:
        frame["id"] = [f"C{i + 1:04d}" for i in range(len(frame))]
    if frame["id"].duplicated().any() or (frame["id"] == "").any():
        raise ValueError("Every complaint needs its own, non-empty 'id'.")
    return frame.to_dict("records")


st.set_page_config(page_title="Mule Network Detector", layout="wide")
st.title("Mule Network Detector")
st.caption("Connects cybercrime complaints that mention the same UPI ID, phone number or bank "
           "account. A link is a lead to check, not proof that anyone is guilty.")

with st.sidebar:
    st.header("Data")
    source = st.radio("Complaints", ["Demo (fake data)", "Upload CSV"])
    if source == "Upload CSV":
        upload = st.file_uploader("Columns: text, and optionally id, date, state", type="csv")
        if upload is None:
            st.info("Upload a CSV file to continue.")
            st.stop()
        try:
            complaints = read_upload(upload)
        except ValueError as error:
            st.error(str(error))
            st.stop()
    else:
        total = st.slider("Number of complaints", 100, 500, 200, 50)
        seed = st.number_input("Dataset number", 1, 100, 7)
        complaints = demo_data(total, seed)

    st.header("Linking rules")
    use_roles = st.checkbox("Skip victims' own numbers and official helplines", True)
    hold_common = st.checkbox("Hold back common items nothing else supports", True)
    louvain = st.checkbox("Split loose groups (Louvain)", False,
                          help="Fewer wrong links, but real groups may be broken up.")

# Reviewer decisions, kept while the browser tab is open.
genuine = st.session_state.setdefault("genuine", set())
approved = st.session_state.setdefault("approved", set())

result = analyse(complaints, use_roles, hold_common, genuine, approved,
                 "louvain" if louvain else "components")
rows = summarise(result, complaints)
by_id = {c["id"]: c for c in complaints}

a, b, c, d = st.columns(4)
a.metric("Complaints", len(complaints))
b.metric("Linked groups", len(result.groups))
c.metric("Complaints in largest group", len(result.groups[0]) if result.groups else 0)
d.metric("Items held for review", len(result.held))

overview_tab, group_tab, review_tab, accuracy_tab = st.tabs(
    ["Overview", "Investigate a group", "Review items", "Accuracy"])

with overview_tab:
    if not result.groups:
        st.warning("No two complaints share an identifier.")
    else:
        st.subheader("Every linked group")
        big = [g for g in result.groups if len(g) > 2] or result.groups
        draw(nx.compose_all([group_graph(result, g) for g in big]))
        st.caption("Grey dots are complaints. Coloured dots are identifiers they share. "
                   "Hover for details.")
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        st.caption("Amounts are the largest figure mentioned in each complaint, added up. "
                   "They are not audited losses.")

with group_tab:
    if result.groups:
        sizes = {f"G{i} ({len(g)} complaints)": g for i, g in enumerate(result.groups, 1)}
        group = sizes[st.selectbox("Group", list(sizes))]
        items = shared_items(result, group)
        row = rows[result.groups.index(group)]
        st.write(f"**{len(group)} complaints**, {row['States']} states, "
                 f"Rs {row['Amount mentioned (Rs)']:,} mentioned. {row['State names']}")
        for node, parts in weak_points(result, group):
            st.warning(f"Check {label(node)}. Without it this group splits into parts of "
                       f"{', '.join(map(str, parts))} complaints.")
        draw(group_graph(result, group), 450)

        st.subheader("Evidence")
        node = st.selectbox("Shared item", [n for n, _ in items], format_func=lambda n:
                            f"{label(n)} ({dict(items)[n]} complaints)")
        if node:
            if st.button("Mark as genuine and stop linking on it"):
                genuine.add(node)
                st.rerun()
            for cid in sorted(set(result.graph[node]) & group):
                complaint = by_id[cid]
                with st.expander(f"{cid}  {complaint.get('state', '')}  {complaint.get('date', '')}"):
                    st.html(highlight(complaint["text"], result.entities[cid]))

        report = pd.DataFrame([
            {"complaint": i, "date": by_id[i].get("date", ""), "state": by_id[i].get("state", ""),
             "shares": "; ".join(label(n) for n, _ in items if i in result.graph[n]),
             "text": by_id[i]["text"]} for i in sorted(group)])
        # Stop spreadsheet programs from running complaint text as a formula.
        report = report.map(lambda v: "'" + v if v.startswith(("=", "+", "-", "@")) else v)
        st.download_button("Download this group as CSV", report.to_csv(index=False),
                           "group_report.csv", "text/csv")

with review_tab:
    st.subheader("Held for review")
    st.write("Many complaints mention these, but those complaints have little else in common. "
             "They may be a real shop or service. They may also be a mule that is the only "
             "clue, so check before dismissing.")
    if not result.held:
        st.info("Nothing is held.")
    for node, ids in sorted(result.held.items(), key=lambda item: -len(item[1])):
        with st.expander(f"{label(node)}, in {len(ids)} complaints"):
            if st.button("Link on it anyway", key=f"approve-{node}"):
                approved.add(node)
                st.rerun()
            for cid in sorted(ids)[:10]:
                st.html(f"<b>{html.escape(cid)}</b> " +
                        highlight(by_id[cid]["text"], result.entities[cid]))
    if genuine or approved:
        st.subheader("Your decisions")
        for node in sorted(genuine):
            st.write(f"Marked genuine: {label(node)}")
        for node in sorted(approved):
            st.write(f"Approved for linking: {label(node)}")
        if st.button("Undo all decisions"):
            genuine.clear()
            approved.clear()
            st.rerun()

with accuracy_tab:
    if source != "Demo (fake data)":
        st.info("Accuracy can only be measured on the demo data, where the true rings are known.")
    else:
        mine = score(complaints, result)
        x, y, z = st.columns(3)
        x.metric("Links that are correct", f"{mine['correct_links']:.1%}")
        y.metric("Real links found", f"{mine['links_found']:.1%}")
        z.metric("Unrelated complaints pulled in", mine["lone_wrongly_linked"])
        st.subheader("Average over 20 datasets of 200 complaints")
        table = pd.DataFrame(comparison()).rename(columns={
            "correct_links": "Links correct", "links_found": "Links found",
            "lone_wrongly_linked": "Unrelated pulled in"})
        st.dataframe(table.style.format({"Links correct": "{:.1%}", "Links found": "{:.1%}",
                                         "Unrelated pulled in": "{:.1f}"}),
                     hide_index=True, width="stretch")
        st.warning("These scores come from fake complaints written for this project. "
                   "They do not show how well it would work on real ones.")
