"""Ask the shop a question. Run with: streamlit run app.py"""
import os

import streamlit as st

from assistant.answer import Assistant
from assistant.database import DB, build

st.set_page_config(page_title="Shop data assistant")


@st.cache_resource(show_spinner="Preparing the shop database")
def get_assistant():
    if not DB.exists():
        build()
    return Assistant()


bot = get_assistant()
st.title("Ask the shop a question")
st.write("Orders from a UK gift shop, December 2010 to December 2011. Try a country, a month, or both.")
question = st.text_input("Your question", "Top 5 products by revenue in Germany in November")
has_model = all(os.environ.get(k) for k in ("LLM_URL", "LLM_MODEL", "LLM_API_KEY"))
use_llm = st.checkbox("Let a language model try questions I don't know", disabled=not has_model,
                      help=None if has_model else "Set LLM_URL, LLM_MODEL and LLM_API_KEY to turn this on.")
if question:
    answer = bot.ask(question, use_llm)
    if answer.status != "ok":
        st.warning(answer.message)
    elif answer.table.empty or answer.table.isna().all(axis=None):
        st.info("No orders match that country and month.")
    elif answer.table.shape == (1, 1):
        st.metric(answer.table.columns[0].replace("_", " "), f"{answer.table.iloc[0, 0]:,}")
    else:
        st.bar_chart(answer.table, x=answer.table.columns[0], y=answer.table.columns[1], sort=False)
        st.dataframe(answer.table, hide_index=True)
    if answer.sql and answer.status == "ok":
        with st.expander("How this was calculated"):
            st.write(f"Matched question type: {answer.question_type}. Details used: {answer.params}")
            st.code(answer.sql, language="sql")
