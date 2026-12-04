import streamlit as st
from graphviz import Digraph
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, KeepTogether
from reportlab.lib.units import mm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics
from reportlab.lib.utils import simpleSplit
from io import BytesIO
from collections import defaultdict, deque
import html

st.set_page_config(page_title="Family Tree Builder", page_icon="🌳", layout="wide")

def init_state():
    if "people" not in st.session_state:
        st.session_state.people = {}
    if "parent_child" not in st.session_state:
        st.session_state.parent_child = set()  # (parent_id, child_id)
    if "spouses" not in st.session_state:
        st.session_state.spouses = set()       # sorted (person_id, spouse_id)
    if "next_id" not in st.session_state:
        st.session_state.next_id = 1

init_state()

def person_label(pid):
    p = st.session_state.people[pid]
    return p["name"] + (f" ({p['birth']}–{p['death']})" if p["birth"] or p["death"] else "")

def parents_of(pid):
    return sorted(a for a, b in st.session_state.parent_child if b == pid)

def children_of(pid):
    return sorted(b for a, b in st.session_state.parent_child if a == pid)

def spouses_of(pid):
    result = []
    for a, b in st.session_state.spouses:
        if a == pid:
            result.append(b)
        elif b == pid:
            result.append(a)
    return sorted(result)

def would_create_cycle(parent_id, child_id):
    # Adding parent -> child is invalid if child is already an ancestor of parent.
    todo = [child_id]
    seen = set()
    while todo:
        current = todo.pop()
        if current == parent_id:
            return True
        if current in seen:
            continue
        seen.add(current)
        todo.extend(children_of(current))
    return False

def add_person(name, birth, death, notes, relation, anchor):
    name = name.strip()
    if not name:
        raise ValueError("Enter a person's name.")
    pid = str(st.session_state.next_id)
    st.session_state.next_id += 1
    st.session_state.people[pid] = {
        "name": name, "birth": birth.strip(), "death": death.strip(), "notes": notes.strip()
    }

    if anchor:
        if relation == "Parent of":
            edge = (pid, anchor)
            if would_create_cycle(*edge):
                del st.session_state.people[pid]
                raise ValueError("That parent relationship would create a family-tree cycle.")
            st.session_state.parent_child.add(edge)
        elif relation == "Child of":
            edge = (anchor, pid)
            if would_create_cycle(*edge):
                del st.session_state.people[pid]
                raise ValueError("That child relationship would create a family-tree cycle.")
            st.session_state.parent_child.add(edge)
        elif relation == "Spouse of":
            st.session_state.spouses.add(tuple(sorted((pid, anchor))))
    return pid

def generation_levels():
    # A person with two parents is placed one level below the earlier of their parents.
    ids = list(st.session_state.people)
    levels = {pid: 0 for pid in ids}
    for _ in range(len(ids)):
        changed = False
        for parent, child in st.session_state.parent_child:
            candidate = levels[parent] + 1
            if candidate > levels[child]:
                levels[child] = candidate
                changed = True
        if not changed:
            break
    return levels

def make_tree_pdf():
    if not st.session_state.people:
        return None
    dot = Digraph("FamilyTree", format="pdf")
    dot.attr(rankdir="TB", splines="ortho", nodesep="0.35", ranksep="0.65",
             pad="0.25", bgcolor="white", concentrate="false")
    dot.attr("node", shape="box", style="rounded,filled", fillcolor="#F1F5F9",
             color="#475569", fontname="Helvetica", fontsize="10", margin="0.12,0.08")
    dot.attr("edge", color="#64748B", arrowsize="0.65")

    for pid, p in st.session_state.people.items():
        label = p["name"]
        dates = " – ".join(x for x in (p["birth"], p["death"]) if x)
        if dates:
            label += "\\n" + dates
        dot.node(pid, label)

    for parent, child in sorted(st.session_state.parent_child):
        dot.edge(parent, child, label="")

    # Dashed, non-directional links distinguish spouses from parent-child links.
    for a, b in sorted(st.session_state.spouses):
        dot.edge(a, b, dir="none", style="dashed", color="#B45309",
                 constraint="false", label="spouse")

    try:
        return dot.pipe(format="pdf")
    except Exception as exc:
        raise RuntimeError(
            "Could not create the tree PDF. Install the Graphviz application as well as "
            "the Python package. See README.txt for instructions. Details: " + str(exc)
        )

def make_list_pdf():
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, rightMargin=18*mm, leftMargin=18*mm,
        topMargin=17*mm, bottomMargin=17*mm, title="Family Members List"
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TreeTitle", parent=styles["Title"], alignment=TA_CENTER,
                                 textColor=colors.HexColor("#1E3A5F"), spaceAfter=5*mm)
    intro_style = ParagraphStyle("Intro", parent=styles["Normal"], textColor=colors.HexColor("#475569"),
                                 fontSize=9, leading=13, spaceAfter=4*mm)
    name_style = ParagraphStyle("PersonName", parent=styles["Normal"], fontSize=10,
                                leading=14, textColor=colors.HexColor("#172554"), spaceAfter=1)
    detail_style = ParagraphStyle("Details", parent=styles["Normal"], fontSize=8.5,
                                  leading=11, textColor=colors.HexColor("#475569"), leftIndent=4*mm)
    story = [
        Paragraph("Family Members", title_style),
        Paragraph("People are listed once and indented according to their generation. "
                  "Relationship details are shown below each name.", intro_style),
    ]

    levels = generation_levels()
    # Sort by generation, then alphabetically; stable and easy to scan.
    ordered = sorted(st.session_state.people, key=lambda pid: (levels[pid], st.session_state.people[pid]["name"].casefold()))
    for pid in ordered:
        p = st.session_state.people[pid]
        indent = min(levels[pid], 8) * 7 * mm
        name = html.escape(p["name"])
        dates = " · ".join(html.escape(x) for x in (p["birth"], p["death"]) if x)
        heading = f"<b>{name}</b>" + (f" <font color='#64748B'>({dates})</font>" if dates else "")
        story.append(Paragraph(heading, ParagraphStyle(
            f"n{pid}", parent=name_style, leftIndent=indent, spaceBefore=2*mm
        )))

        parent_names = [html.escape(st.session_state.people[x]["name"]) for x in parents_of(pid)]
        spouse_names = [html.escape(st.session_state.people[x]["name"]) for x in spouses_of(pid)]
        child_names = [html.escape(st.session_state.people[x]["name"]) for x in children_of(pid)]
        details = []
        if parent_names:
            details.append("<b>Parents:</b> " + ", ".join(parent_names))
        if spouse_names:
            details.append("<b>Spouse(s):</b> " + ", ".join(spouse_names))
        if child_names:
            details.append("<b>Children:</b> " + ", ".join(child_names))
        if p["notes"]:
            details.append("<b>Notes:</b> " + html.escape(p["notes"]))
        if details:
            story.append(Paragraph("<br/>".join(details), ParagraphStyle(
                f"d{pid}", parent=detail_style, leftIndent=indent + 4*mm
            )))
        story.append(Spacer(1, 1.5*mm))

    doc.build(story)
    return buffer.getvalue()

st.title("🌳 Family Tree Builder")
st.write("Add family members, connect them to people already entered, and export a family-tree chart and an indented members list as PDFs.")

with st.sidebar:
    st.header("Add a person")
    with st.form("add_person_form", clear_on_submit=True):
        name = st.text_input("Full name *")
        c1, c2 = st.columns(2)
        birth = c1.text_input("Birth year/date")
        death = c2.text_input("Death year/date")
        notes = st.text_input("Notes (optional)")
        existing = list(st.session_state.people)
        relation = st.selectbox("Relationship to an existing person",
                                ["Start a new branch", "Parent of", "Child of", "Spouse of"])
        anchor = None
        if existing and relation != "Start a new branch":
            selected = st.selectbox("Choose the existing person", existing,
                                    format_func=person_label)
            anchor = selected
        submitted = st.form_submit_button("Add person", type="primary")
        if submitted:
            try:
                add_person(name, birth, death, notes, relation, anchor)
                st.success(f"Added {name.strip()}.")
                st.rerun()
            except ValueError as e:
                st.error(str(e))

st.subheader("Your family")
if not st.session_state.people:
    st.info("Start by adding one person in the left panel. You can then add their parents, children, or spouse.")
else:
    rows = []
    for pid, p in st.session_state.people.items():
        rows.append({
            "Name": p["name"],
            "Birth": p["birth"],
            "Death": p["death"],
            "Parents": ", ".join(st.session_state.people[x]["name"] for x in parents_of(pid)),
            "Spouse(s)": ", ".join(st.session_state.people[x]["name"] for x in spouses_of(pid)),
            "Children": ", ".join(st.session_state.people[x]["name"] for x in children_of(pid)),
        })
    st.dataframe(rows, use_container_width=True, hide_index=True)

    st.subheader("Add another parent or relationship")
    with st.expander("Connect two people already in the list"):
        ids = list(st.session_state.people)
        with st.form("connect_form"):
            relationship = st.selectbox("Relationship", ["Parent of", "Spouse of"])
            left = st.selectbox("Person", ids, format_func=person_label, key="left_person")
            right = st.selectbox("Related person", ids, format_func=person_label, key="right_person")
            connect = st.form_submit_button("Save relationship")
            if connect:
                if left == right:
                    st.error("A person cannot be related to themselves.")
                elif relationship == "Spouse of":
                    st.session_state.spouses.add(tuple(sorted((left, right))))
                    st.success("Spouse relationship added.")
                    st.rerun()
                elif would_create_cycle(left, right):
                    st.error("That parent relationship would create a cycle.")
                else:
                    st.session_state.parent_child.add((left, right))
                    st.success("Parent-child relationship added.")
                    st.rerun()

    col1, col2 = st.columns(2)
    with col1:
        try:
            tree_pdf = make_tree_pdf()
            st.download_button("Download family tree PDF", data=tree_pdf,
                               file_name="family_tree.pdf", mime="application/pdf",
                               use_container_width=True)
        except RuntimeError as e:
            st.error(str(e))
    with col2:
        list_pdf = make_list_pdf()
        st.download_button("Download names list PDF", data=list_pdf,
                           file_name="family_members_list.pdf", mime="application/pdf",
                           use_container_width=True)

    with st.expander("Remove a person"):
        to_remove = st.selectbox("Select person to remove", list(st.session_state.people),
                                 format_func=person_label, key="remove_person")
        if st.button("Remove selected person"):
            del st.session_state.people[to_remove]
            st.session_state.parent_child = {
                edge for edge in st.session_state.parent_child if to_remove not in edge
            }
            st.session_state.spouses = {
                edge for edge in st.session_state.spouses if to_remove not in edge
            }
            st.rerun()

st.caption("Tip: add both parents separately if known. Use “Connect two people already in the list” to attach a second parent or correct a relationship later.")
