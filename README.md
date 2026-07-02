# Autonomous Code Healer

A proof-of-concept (PoC) autonomous agent that detects failed tests, patches code via LLM tool calling, and delivers fixes through automated GitHub Pull Requests.

Built with LangGraph to demonstrate agentic control flows and automated CI/CD-like workflows.

## Architecture Overview

The system operates on a cyclical state machine (`src/agent.py`) decoupled from the target application logic:

1. **QA Node**: Invokes `pytest` to validate `tests/test_data_parser.py`. If tests fail, it captures the stderr/stdout tracebacks to inform the LLM.
2. **Coder Node (LLM)**: An agentic loop using Google Gemini 3.5-flash. It analyzes tracebacks and plans file system operations.
3. **Tool Node**: Executes `read_file` or `replace_code_block` to modify files. Requires human confirmation for all write operations.
4. **Delivery Node**: Upon test success, the agent triggers Git commands to push a new branch and creates a GitHub Pull Request via the GitHub REST API.

## Project Structure

```text
.
|-- src/
|   |-- __init__.py
|   |-- agent.py              # LangGraph state machine & logic
|   |-- tools.py              # Tool definitions (list, read, replace)
|   |-- data_parser.py        # Target module for repair
|-- tests/
|   |-- test_api.py           # API connectivity verification
|   |-- test_data_parser.py   # Test cases triggering the bug
|-- docker-compose.yml
|-- Dockerfile
|-- requirements.txt
```

## Getting Started

### Prerequisites

* Python 3.10+
* Docker & Docker Compose
* Google Gemini API Key
* GitHub Personal Access Token (with repo scope)

### Environment Setup

Create a `.env` file in the root directory:

```
GEMINI_API_KEY=your_gemini_api_key
GITHUB_TOKEN=your_github_personal_access_token
GITHUB_REPO=your_github_username/your_repository_name
```

### Usage (Docker)

1. Build and run the development container:
```
docker-compose up -d --build
```

2. Access the container environment:
```
docker exec -it code-healer-dev bash
```

3. Initialize and run the agent:
```
python src/agent.py
```

The agent will automatically execute `pytest` on the test suite, identify the TypeError in `data_parser.py`, perform an interactive repair, and raise a Pull Request.

## Notes

* Security: File modifications are protected by an interactive human-in-the-loop prompt.
* Safety: Includes a pre-flight check to prevent redundant or infinite modification attempts.