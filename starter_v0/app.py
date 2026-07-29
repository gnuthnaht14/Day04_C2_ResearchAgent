import streamlit as st
from pathlib import Path
from env_loader import load_lab_env
from providers import make_provider
from tools import load_tool_declarations, to_openai_tools
from chat import run_model_tool_loop

ROOT = Path(__file__).parent
ARTIFACTS_DIR = ROOT / "artifacts"

load_lab_env(ROOT)

st.set_page_config(page_title="Research Agent UI", layout="wide")
st.title("🤖 Research Agent - Demo UI")

# Sidebar settings
with st.sidebar:
    st.header("⚙️ Configuration")
    provider_name = st.selectbox("Provider", ["gemini", "openrouter", "openai", "anthropic"], index=0)
    version = st.text_input("Version", value="v0")
    max_tool_rounds = st.number_input("Max Tool Rounds", min_value=1, max_value=10, value=4)
    if st.button("Clear Chat"):
        st.session_state.messages = []
        st.session_state.history = []
        st.rerun()

st.caption(f"Version: {version} | Provider: {provider_name}")

# Initialize resources
system_prompt_path = ARTIFACTS_DIR / "system_prompt.md"
tools_yaml_path = ARTIFACTS_DIR / "tools.yaml"

system_prompt = system_prompt_path.read_text(encoding="utf-8") if system_prompt_path.exists() else ""
tool_declarations = load_tool_declarations(tools_yaml_path) if tools_yaml_path.exists() else []
openai_tools = to_openai_tools(tool_declarations)

if "messages" not in st.session_state:
    st.session_state.messages = []
if "history" not in st.session_state:
    st.session_state.history = []

# Display chat history
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if "tools" in msg and msg["tools"]:
            with st.expander("🛠️ Tool Execution Trace"):
                st.json(msg["tools"])

# Handle User input
if prompt := st.chat_input("Nhập câu hỏi research..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Agent đang suy nghĩ & gọi tool..."):
            try:
                provider = make_provider(provider_name)
                messages = [
                    {"role": "system", "content": system_prompt},
                    *st.session_state.history,
                    {"role": "user", "content": prompt},
                ]
                
                result = run_model_tool_loop(
                    provider=provider,
                    messages=messages,
                    tools=openai_tools,
                    model=None,
                    max_tool_rounds=max_tool_rounds,
                )

                response = result.get("assistant_text", "")
                rounds = result.get("rounds", [])
                tool_events = result.get("tool_events", [])

                st.markdown(response)

                if tool_events:
                    with st.expander("🛠️ Tool Execution Trace"):
                        st.json(tool_events)

                # Update history & messages
                st.session_state.history.append({"role": "user", "content": prompt})
                st.session_state.history.append({"role": "assistant", "content": response})
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": response,
                    "tools": tool_events,
                })
            except Exception as exc:
                st.error(f"Lỗi khi xử lý: {exc}")

