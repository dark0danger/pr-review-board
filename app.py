"""app.py - a small Streamlit front end for the review board."""
import streamlit as st

from pr_review_board.agents import render_report
from pr_review_board.workflow import build_workflow

st.set_page_config(page_title="PR Review Board", page_icon="🧑‍⚖️")
st.title("PR Review Board")
st.write(
    "Paste a unified diff. A supervisor sends it to a security agent, a style agent "
    "and a tests agent, then a summary agent gives the verdict."
)

diff_text = st.text_area(
    "Unified diff",
    height=320,
    placeholder="diff --git a/app/db.py b/app/db.py ...",
)

if st.button("Review"):
    if not diff_text.strip():
        st.warning("Paste a diff first.")
    else:
        workflow = build_workflow()
        final_state = {}

        with st.status("Review board is working...", expanded=True) as status:
            for step in workflow.stream(
                {"diff": diff_text},
                stream_mode="updates",
                config={"recursion_limit": 25},
            ):
                for node_name, output in step.items():
                    output = output or {}
                    final_state.update(output)
                    st.write(f"**{node_name}**")
                    for line in output.get("trace", [])[-1:]:
                        st.caption(line)
            status.update(label="Review complete", state="complete")

        if final_state.get("error"):
            st.error(final_state["error"])
        else:
            st.markdown(render_report(final_state))
            if final_state.get("decision") == "REQUEST CHANGES":
                st.error("Verdict: REQUEST CHANGES")
            elif final_state.get("decision") == "COMMENT":
                st.warning("Verdict: COMMENT")
            else:
                st.success("Verdict: APPROVE")
