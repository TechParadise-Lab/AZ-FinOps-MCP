# Azure FinOps MCP Server

A Model Context Protocol (MCP) server providing comprehensive Azure FinOps capabilities for AI agents and assistants.

## Features

- **Cost Analysis**: Query and analyze Azure costs by service, resource group, tags, and custom dimensions
- **Budget Management**: Create, monitor, and manage Azure budgets with alerts
- **Optimization Recommendations**: Get Azure Advisor cost recommendations and VM rightsizing suggestions
- **Reservation Insights**: View reservation recommendations and utilization metrics
- **Custom Date Ranges**: Query costs for any date range with flexible time period options

## Prerequisites

- Python 3.10+
- Azure subscription with Cost Management enabled
- Azure credentials (Service Principal, Azure CLI, or Managed Identity)

### Required Azure RBAC Permissions

| Role | Purpose |
|------|---------|
| Cost Management Reader | Read cost data, budgets, and recommendations |
| Cost Management Contributor | Create/modify budgets |
| Reservation Reader | View reservation details |
| Advisor Reader | Access optimization recommendations |

## Installation

```bash
# Clone the repository
git clone https://github.com/TechParadise-Lab/AZ_FinOps_MCP.git
cd AZ_FinOps_MCP

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -e .

# Or with uv (recommended)
uv pip install -e .
```

## Configuration

1. Copy the environment template:
   ```bash
   cp .env.example .env
   ```

2. Configure your Azure credentials in `.env`:
   ```env
   AZURE_AUTH_METHOD=azure_cli
   # Or for Service Principal:
   # AZURE_TENANT_ID=your-tenant-id
   # AZURE_CLIENT_ID=your-client-id
   # AZURE_CLIENT_SECRET=your-client-secret
   ```

### Authentication Methods

| Method | Environment Variables | Use Case |
|--------|----------------------|----------|
| Azure CLI | `AZURE_AUTH_METHOD=azure_cli` | Local development |
| Service Principal (Secret) | `AZURE_TENANT_ID`, `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET` | CI/CD, automation |
| Service Principal (Certificate) | `AZURE_TENANT_ID`, `AZURE_CLIENT_ID`, `AZURE_CLIENT_CERTIFICATE_PATH` | High-security |
| Managed Identity | `AZURE_AUTH_METHOD=managed_identity` | Azure-hosted apps |
| Default (auto-chain) | `AZURE_AUTH_METHOD=default` | Production |

## Running the Server

### Development Mode (with MCP Inspector)

```bash
cd src
mcp dev finops_mcp/server.py
```

### Production Mode (stdio)

```bash
python -m finops_mcp.server
```

---

## 🚀 Quick Start Guide for New Users

Follow these steps to get the Azure FinOps MCP server running with VS Code Copilot:

### Step 1: Prerequisites Check

```bash
# Verify Python version (3.10+ required)
python --version

# Verify Azure CLI is installed
az --version

# Login to Azure (if not already)
az login
```

### Step 2: Clone and Install

```bash
# Clone the repository
git clone https://github.com/TechParadise-Lab/AZ_FinOps_MCP.git
cd AZ_FinOps_MCP

# Create and activate virtual environment
python -m venv .venv

# Windows:
.venv\Scripts\activate

# macOS/Linux:
source .venv/bin/activate

# Install the package
pip install -e .
```

### Step 3: Configure Azure Authentication

```bash
# Copy environment template
cp .env.example .env

# Edit .env and set:
# AZURE_AUTH_METHOD=azure_cli
```

### Step 4: Test the Server (Optional)

```bash
# Run in development mode to verify it works
cd src
mcp dev finops_mcp/server.py

# You should see the MCP Inspector open with 16 available tools
```

### Step 5: Configure VS Code

Choose **ONE** of the following options:

---

## VS Code Integration

### Option A: Workspace-Level (Recommended for Teams)

This makes the MCP server available when you open the `AZ_FinOps_MCP` folder in VS Code.

1. The `.vscode/mcp.json` file is already included. Open it and verify:

```json
{
  "servers": {
    "az-finops": {
      "command": "python",
      "args": ["-m", "finops_mcp.server"],
      "cwd": "${workspaceFolder}/src",
      "env": {
        "AZURE_AUTH_METHOD": "azure_cli"
      }
    }
  }
}
```

2. Open the folder in VS Code:
   ```bash
   code .
   ```

3. VS Code will detect the MCP server and prompt to start it.

---

### Option B: User-Level Global (Recommended for Personal Use)

This makes the MCP server available in **all** VS Code workspaces.

1. Open VS Code Settings JSON:
   - Press `Ctrl+Shift+P` (Windows/Linux) or `Cmd+Shift+P` (macOS)
   - Type: `Preferences: Open User Settings (JSON)`
   - Press Enter

2. Add the MCP server configuration:

```json
{
  "mcp": {
    "servers": {
      "az-finops": {
        "command": "python",
        "args": ["-m", "finops_mcp.server"],
        "cwd": "C:/path/to/AZ_FinOps_MCP/src",
        "env": {
          "AZURE_AUTH_METHOD": "azure_cli"
        }
      }
    }
  }
}
```

> ⚠️ **Important**: Replace `C:/path/to/AZ_FinOps_MCP` with your actual installation path.

**Windows path examples:**
- `"cwd": "C:/Users/YourName/Projects/AZ_FinOps_MCP/src"`
- `"cwd": "D:/repos/AZ_FinOps_MCP/src"`

**macOS/Linux path examples:**
- `"cwd": "/Users/yourname/projects/AZ_FinOps_MCP/src"`
- `"cwd": "/home/yourname/repos/AZ_FinOps_MCP/src"`

---

### Option C: Global MCP Config File

For advanced users who want to keep MCP configs separate:

1. Create/edit `~/.vscode/mcp.json` (or `%APPDATA%\Code\User\mcp.json` on Windows):

```json
{
  "servers": {
    "az-finops": {
      "command": "python",
      "args": ["-m", "finops_mcp.server"],
      "cwd": "/absolute/path/to/AZ_FinOps_MCP/src",
      "env": {
        "AZURE_AUTH_METHOD": "azure_cli"
      }
    }
  }
}
```

---

### Step 6: Verify MCP Server is Running

1. Open VS Code
2. Open GitHub Copilot Chat (`Ctrl+Shift+I` or click the Copilot icon)
3. Look for the **🔧 Tools** indicator showing `az-finops` is connected
4. Or type: `@az-finops` to see available tools

### Step 7: Start Using!

Try these example prompts in Copilot Chat:

```
What are my Azure costs for the last 30 days?
Show me cost breakdown by service
List all my Azure subscriptions
What are the Advisor cost recommendations?
```

---

## Troubleshooting

### Server Not Starting?

1. **Check Python path**: Ensure `python` command works in terminal
2. **Check virtual environment**: Make sure dependencies are installed
3. **Check Azure login**: Run `az account show` to verify authentication

### Authentication Errors?

```bash
# Re-authenticate with Azure
az login

# Verify you have access to Cost Management
az account show
az costmanagement query --scope "/subscriptions/YOUR_SUB_ID" --timeframe MonthToDate --type Usage
```

### Still Having Issues?

Check the VS Code Output panel:
1. Press `Ctrl+Shift+U` to open Output
2. Select "MCP" from the dropdown
3. Look for error messages

---

## Available Tools (16 tools)

### Cost Analysis
| Tool | Description |
|------|-------------|
| `get_cost_summary` | Get aggregated cost summary for a subscription |
| `get_cost_by_service` | Breakdown costs by Azure service |
| `get_cost_by_resource_group` | Costs grouped by resource group |
| `get_cost_by_tag` | Costs grouped by tag values |
| `get_daily_cost_trend` | Daily cost trend for visualization |
| `query_costs` | Flexible cost query with custom filters and groupings |

### Budget Management
| Tool | Description |
|------|-------------|
| `list_budgets` | List all budgets for a scope |
| `get_budget` | Get details for a specific budget |
| `create_budget` | Create a new budget with optional alerts |
| `delete_budget` | Delete an existing budget |

### Optimization & Recommendations
| Tool | Description |
|------|-------------|
| `get_advisor_recommendations` | Azure Advisor cost recommendations |
| `get_vm_rightsizing_recommendations` | VM resize/shutdown recommendations |
| `get_reservation_recommendations` | Reservation purchase recommendations |
| `get_cost_anomalies` | Detect unusual spending patterns |

### Utility
| Tool | Description |
|------|-------------|
| `list_subscriptions` | List accessible Azure subscriptions |
| `get_auth_status` | Check authentication status |

## Example Prompts

```
"What are my Azure costs for the last 30 days?"
"Show me cost breakdown by service for my subscription"
"Create a monthly budget of $5000 with 80% and 100% alerts"
"What are the Azure Advisor cost recommendations?"
"Compare my costs between May and June 2024"
"Which resource groups are spending the most?"
```

## Security

⚠️ **Important Security Practices**

- **Never commit credentials** - The `.env` file is in `.gitignore` and should never be committed
- **Use `.env.example`** - Copy to `.env` and configure locally
- **Least privilege** - Use the minimum required Azure RBAC roles
- **Rotate secrets** - Regularly rotate Service Principal credentials

### Corporate Proxy / SSL Issues

If you're behind a corporate proxy with SSL inspection, you may encounter SSL certificate verification errors. Here are the solutions:

#### Option 1: Add Corporate Root CA to Python (Recommended)

```bash
# Find your Python's certificate bundle location
python -c "import certifi; print(certifi.where())"

# Append your corporate root CA to the bundle
# Get the .pem file from your IT department and append it
cat /path/to/corporate-ca.pem >> /path/to/python/site-packages/certifi/cacert.pem
```

#### Option 2: Set Environment Variable for CA Bundle

```bash
# Point to a combined certificate bundle
export REQUESTS_CA_BUNDLE=/path/to/combined-ca-bundle.pem
export SSL_CERT_FILE=/path/to/combined-ca-bundle.pem
```

Or in your `.env` file:
```env
REQUESTS_CA_BUNDLE=/path/to/combined-ca-bundle.pem
SSL_CERT_FILE=/path/to/combined-ca-bundle.pem
```

#### Option 3: Disable SSL Verification (Development Only)

⚠️ **WARNING**: Only use this in trusted corporate environments where you understand the security implications. Never use in production or untrusted networks.

Set this environment variable to disable SSL verification:

```bash
# In your shell
export AZURE_CLI_DISABLE_CONNECTION_VERIFICATION=1
```

Or in your `.env` file:
```env
AZURE_CLI_DISABLE_CONNECTION_VERIFICATION=1
```

Or in VS Code's `mcp.json`:
```json
{
  "servers": {
    "az-finops": {
      "command": "python",
      "args": ["-m", "finops_mcp.server"],
      "cwd": "${workspaceFolder}/src",
      "env": {
        "AZURE_AUTH_METHOD": "azure_cli",
        "AZURE_CLI_DISABLE_CONNECTION_VERIFICATION": "1"
      }
    }
  }
}
```

#### Troubleshooting SSL Errors

Common error messages and solutions:

| Error | Solution |
|-------|----------|
| `CERTIFICATE_VERIFY_FAILED` | Corporate proxy intercepting traffic - use Options 1 or 2 |
| `unable to get local issuer certificate` | Missing intermediate CA - add full certificate chain |
| `self signed certificate in certificate chain` | Corporate root CA not trusted - use Option 1 |

**Testing SSL connectivity:**
```bash
# Test Azure CLI connection
az account show

# If this works but Python fails, it's a Python certificate issue
# Use Option 1 or 2 to fix
```

## Development

### Running Tests

```bash
pytest tests/ -v
```

### Code Style

```bash
ruff check src/
ruff format src/
```

## Project Structure

```
AZ_FinOps_MCP/
├── src/
│   └── finops_mcp/
│       ├── __init__.py
│       ├── server.py          # MCP server entry point
│       ├── config.py          # Configuration management
│       ├── auth/              # Azure authentication
│       ├── tools/             # MCP tool implementations
│       └── utils/             # Shared utilities
├── tests/
├── .env.example               # Environment template
├── pyproject.toml             # Project configuration
└── README.md
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## License

MIT License - see [LICENSE](LICENSE) for details.

## Acknowledgments

- Built with [FastMCP](https://github.com/modelcontextprotocol/python-sdk)
- Uses [Azure SDK for Python](https://github.com/Azure/azure-sdk-for-python)
