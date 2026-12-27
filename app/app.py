import json
import os

import streamlit as st
from databricks import sql
from databricks.sdk import WorkspaceClient
from databricks.sdk.core import Config

cfg = Config()
G = "bev_dev.gold"
cap = lambda n: max(1, min(int(n), 20))


def query(q, params=None):
    with sql.connect(server_hostname=cfg.host,
                     http_path=f"/sql/1.0/warehouses/{os.environ['WAREHOUSE_ID']}",
                     credentials_provider=lambda: cfg.authenticate) as conn:
        with conn.cursor() as cur:
            cur.execute(q, params)
            return [r.asDict() for r in cur.fetchall()]


def stores_to_visit(status="all", limit=5):
    return query(f"""SELECT store_name, status, lost_weekly_bottles, last_order_date
        FROM {G}.store_visit_list WHERE :s = 'all' OR status = :s
        ORDER BY lost_weekly_bottles DESC LIMIT {cap(limit)}""", {"s": status})


def demand_forecast(name_contains="", limit=10):
    return query(f"""SELECT item_no, item_name, week, forecast_bottles
        FROM {G}.demand_forecast WHERE contains(upper(item_name), upper(:n))
        ORDER BY forecast_bottles DESC LIMIT {cap(limit)}""", {"n": name_contains})


def top_categories(year=2026, limit=5):
    return query(f"""SELECT category_name, sum(sales_usd) AS sales_usd
        FROM {G}.monthly_category WHERE year(month) = {int(year)}
        GROUP BY category_name ORDER BY sales_usd DESC LIMIT {cap(limit)}""")


TOOLS = {f.__name__: f for f in [stores_to_visit, demand_forecast, top_categories]}


def spec(name, desc, props):
    return {"type": "function", "function": {"name": name, "description": desc,
            "parameters": {"type": "object", "properties": props}}}


INT, STR = {"type": "integer"}, {"type": "string"}
SPECS = [
    spec("stores_to_visit", "Stores that stopped or sharply changed ordering",
         {"status": {"type": "string", "enum": ["all", "stopped", "sharp_change"]}, "limit": INT}),
    spec("demand_forecast", "Next week forecast in bottles for top 100 items",
         {"name_contains": STR, "limit": INT}),
    spec("top_categories", "Top categories by sales USD in a year (2026 data ends 30 Nov)",
         {"year": INT, "limit": INT}),
]

SYSTEM = ("You are a sales assistant. Use only tool results for numbers. "
          "If no tool can answer, say you don't have that data. Answer in the user's language.")


def ask(history):
    llm = WorkspaceClient().serving_endpoints.get_open_ai_client()
    messages = [{"role": "system", "content": SYSTEM}] + history
    data = []
    for _ in range(4):
        msg = llm.chat.completions.create(model=os.environ["LLM_ENDPOINT"], messages=messages,
                                          tools=SPECS, temperature=0, max_tokens=700).choices[0].message
        if not msg.tool_calls:
            return msg.content, data
        messages.append({"role": "assistant", "content": msg.content or "",
                         "tool_calls": [c.model_dump() for c in msg.tool_calls]})
        for c in msg.tool_calls:
            try:
                result = TOOLS[c.function.name](**json.loads(c.function.arguments or "{}"))
                data.append((c.function.name, result))
            except Exception as e:
                result = {"error": str(e)}
            messages.append({"role": "tool", "tool_call_id": c.id,
                             "content": json.dumps(result, default=str)})
    return "محتاج سؤال أبسط.", data


st.set_page_config(page_title="Sales Agent", page_icon="📊")
st.markdown("<style>[data-testid='stChatMessage'] p, [data-testid='stChatMessage'] li "
            "{unicode-bidi: plaintext; text-align: start}</style>", unsafe_allow_html=True)
st.title("📊 مساعد المبيعات")

history = st.session_state.setdefault("history", [])
for m in history:
    st.chat_message(m["role"]).markdown(m["content"])

if q := st.chat_input("اسأل عن المحلات أو التوقع أو المبيعات"):
    history.append({"role": "user", "content": q})
    st.chat_message("user").markdown(q)
    with st.chat_message("assistant"):
        with st.spinner("..."):
            answer, data = ask(history[-6:])
        st.markdown(answer)
        for name, rows in data:
            with st.expander(f"الداتا: {name}"):
                st.dataframe(rows)
    history.append({"role": "assistant", "content": answer})