"""
Autonomous Code Healer - Main Agent Workflow
Defines the LangGraph state machine for automated testing, debugging, and PR delivery.
"""
import os
import subprocess
import time
from typing import TypedDict, Annotated, List
from dotenv import load_dotenv
from github import Github
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import BaseMessage, SystemMessage, HumanMessage, ToolMessage
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages

# Import tools from the separated module
from tools import list_directory, read_file, replace_code_block

load_dotenv()
llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash", temperature=0)

tools_list = [list_directory, read_file, replace_code_block]
llm_with_tools = llm.bind_tools(tools_list)

class AgentState(TypedDict):
    error_log: str
    iteration: int
    tool_steps: int
    messages: Annotated[List[BaseMessage], add_messages]

def run_qa_test(state: AgentState):
    """Executes the test suite and captures tracebacks to inform the Coder node."""
    current_iter = state.get("iteration", 0) + 1
    print(f"[QA Node] Running test iteration {current_iter}...")
    
    # Run tests specifically in the tests/ directory
    result = subprocess.run(["pytest", "tests/"], capture_output=True, text=True)
    
    if result.returncode == 0:
        print("[QA Node] All tests passed.")
        return {"error_log": "PASS", "iteration": current_iter, "tool_steps": 0}
    
    print("[QA Node] Test failed. Escalating to Coder...")
    error_msg = result.stdout + "\n" + result.stderr
    
    qa_feedback = HumanMessage(content=(
        f"QA test iteration {current_iter} failed. Here is the latest error log:\n"
        f"```text\n{error_msg}\n```\n"
        f"Please use the provided tools to inspect the project structure, locate the issue, and apply a precise fix."
    ))

    return {"error_log": error_msg, "iteration": current_iter, "tool_steps": 0, "messages": [qa_feedback]}

def call_coder(state: AgentState):
    """Invokes the LLM with the error context to determine necessary file system operations."""
    print("[Coder Node] Analyzing logs and planning fix...")
    
    system_instruction = SystemMessage(content=(
        "You are an autonomous Senior Python Backend Engineer Agent tasked with resolving failing pytest suites.\n\n"
        "### REASONING ENGINE (Chain of Thought)\n"
        "1. ANATOMY: Identify the exact Exception type and the file/line number from the traceback.\n"
        "2. CONTEXT: Use `read_file` to inspect the target file.\n"
        "3. ROOT CAUSE: Deduce why the code failed (e.g., parsing a string instead of a dict).\n"
        "4. RESOLUTION: Apply the exact fix using `replace_code_block`.\n\n"
        "### HISTORICAL DEBUGGING PATTERNS\n"
        "- Case A (Type Mismatch): Code attempts dict operations on a JSON String. \n"
        "  *Action*: Import `json` and use `json.loads` before accessing keys.\n"
        "- Case B (Missing Keys): `KeyError`.\n"
        "  *Action*: Use `.get()` with defaults.\n\n"
        "### STRICT TOOL RULES\n"
        "1. The `search_block` MUST be an EXACT substring of the raw file. Match whitespace perfectly.\n"
        "2. Once you achieve a successful `replace_code_block`, output NO further tool calls."
    ))
    
    full_messages = [system_instruction] + state["messages"]
    
    # Handle API rate limits (HTTP 429) gracefully to prevent workflow crashes
    max_retries = 3
    for attempt in range(max_retries):
        try:
            response = llm_with_tools.invoke(full_messages)
            return {"messages": [response]}
        except Exception as e:
            if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e):
                wait_time = 30
                print(f"  [API] Quota exhausted (429 Error). Waiting {wait_time}s before retry ({attempt+1}/{max_retries})...")
                time.sleep(wait_time)
            else:
                raise e
                
    print("  [API] Failed after max retries.")
    return {"messages": []}

def execute_tools(state: AgentState):
    """Safely executes tool calls requested by the LLM with human-in-the-loop verification."""
    print("[Tool Node] Executing requested tools...")
    last_message = state["messages"][-1]
    tool_messages = []
    current_tool_steps = state.get("tool_steps", 0) + 1
    
    tools_map = {
        "list_directory": list_directory,
        "read_file": read_file,
        "replace_code_block": replace_code_block
    }
    
    if not hasattr(last_message, "tool_calls"):
        return {"messages": tool_messages, "tool_steps": current_tool_steps}

    for tool_call in last_message.tool_calls:
        t_name = tool_call["name"]
        t_args = tool_call["args"]
        t_id = tool_call["id"]
        
        print(f"  -> AI is calling tool: [{t_name}] with args: {t_args}")
        
        if t_name in ["list_directory", "read_file"]:
            tool_result = tools_map[t_name].invoke(t_args)
            
        elif t_name == "replace_code_block":
            file_path = t_args.get("file_path")
            search_block = t_args.get("search_block")
            replace_block = t_args.get("replace_block")
            
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    file_content = f.read()
                
                if search_block not in file_content:
                    tool_result = f"Error: search_block not found in {file_path}. Ensure exact match with raw file."
                    tool_messages.append(ToolMessage(content=str(tool_result), tool_call_id=t_id))
                    continue
                    
            except Exception as e:
                tool_messages.append(ToolMessage(content=f"Error reading file for validation: {e}", tool_call_id=t_id))
                continue

            print(f"\n[Security Prompt] AI requests file modification: {file_path}")
            print(f"--- Search Block ---\n{search_block}\n--------------------")
            print(f"--- Replace Block ---\n{replace_block}\n--------------------")
            
            user_decision = input("Allow execution? (y/n): ")
            if user_decision.strip().lower() == 'y':
                tool_result = tools_map[t_name].invoke(t_args)
                print(f"  -> Result: {tool_result}")
            else:
                print("Modification rejected.")
                tool_result = "Execution rejected by human."
        else:
            tool_result = f"Error: Tool {t_name} not found."
            
        tool_messages.append(ToolMessage(content=str(tool_result), tool_call_id=t_id))
        
    return {"messages": tool_messages, "tool_steps": current_tool_steps}

def run_git_delivery(state: AgentState):
    """Automates branch creation, commits, and GitHub Pull Request generation upon success."""
    print("[Delivery Node] Initiating automated PR process...")
    
    github_token = os.getenv("GITHUB_TOKEN")
    repo_name = os.getenv("GITHUB_REPO")
    
    if not github_token or not repo_name:
        print("[Delivery Node] Missing GITHUB_TOKEN or GITHUB_REPO. Skipping PR creation.")
        return state
        
    branch_name = f"fix/auto-healer-loop-{state['iteration']}"
    commit_msg = f"fix: resolve type error in data_parser (Iteration {state['iteration']})"
    
    pr_title = f"fix: handle json string parsing in data_parser"
    pr_body = (
        "## Description\n"
        "Automated fix generated by Autonomous Code Healer.\n\n"
        "**Issue:** `TypeError: string indices must be integers` due to unparsed JSON payload.\n"
        "**Fix:** Implemented pre-validation using `json.loads` to safely parse string inputs into dicts before access.\n\n"
        "*Note: All local pytest cases passed successfully.*"
    )
    
    try:
        subprocess.run(["git", "checkout", "-b", branch_name], capture_output=True, text=True)
        subprocess.run(["git", "add", "."], capture_output=True, text=True)
        subprocess.run(["git", "commit", "-m", commit_msg], capture_output=True, text=True)
        
        remote_url = f"https://{github_token}@github.com/{repo_name}.git"
        push_result = subprocess.run(
            ["git", "push", "--set-upstream", remote_url, branch_name], 
            capture_output=True, text=True
        )
        
        if push_result.returncode != 0:
            print(f"[Delivery Node] Git Push failed: {push_result.stderr}")
            return state
            
        print("[Delivery Node] Branch pushed successfully. Creating PR via GitHub API...")
        
        g = Github(github_token)
        repo = g.get_repo(repo_name)
        pr = repo.create_pull(title=pr_title, body=pr_body, head=branch_name, base="main")
        
        print(f"[Delivery Node] PR created successfully: {pr.html_url}")
        
    except Exception as e:
        print(f"[Delivery Node] Git automation encountered an error: {e}")
        
    return state

def should_continue_qa(state: AgentState):
    if state["error_log"] == "PASS":
        return "git_delivery"
    if state["iteration"] >= 3:
        print("[System] Max iterations reached. Terminating to prevent loop.")
        return "end"
    return "coder"

def should_continue_coder(state: AgentState):
    if state.get("tool_steps", 0) >= 5:
        print("[System] Tool execution loop detected. Returning to QA.")
        return "qa_tester"
        
    last_message = state["messages"][-1]
    if hasattr(last_message, "tool_calls") and last_message.tool_calls:
        return "tools"
    return "qa_tester"

# Graph construction
workflow = StateGraph(AgentState)

workflow.add_node("qa_tester", run_qa_test)
workflow.add_node("coder", call_coder)
workflow.add_node("tools", execute_tools)
workflow.add_node("git_delivery", run_git_delivery)

workflow.set_entry_point("qa_tester")

workflow.add_conditional_edges(
    "qa_tester", 
    should_continue_qa, 
    {"git_delivery": "git_delivery", "end": END, "coder": "coder"}
)
workflow.add_conditional_edges(
    "coder",
    should_continue_coder,
    {"tools": "tools", "qa_tester": "qa_tester"}
)
workflow.add_edge("tools", "coder")
workflow.add_edge("git_delivery", END)

app = workflow.compile()

if __name__ == "__main__":
    print("Starting Autonomous Code Healer Agent...")
    app.invoke({"error_log": "", "iteration": 0, "tool_steps": 0, "messages": []})