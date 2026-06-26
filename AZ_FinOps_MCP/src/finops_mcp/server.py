"""
Azure FinOps MCP Server - Main Entry Point

This MCP server provides comprehensive Azure FinOps capabilities including:
- Cost analysis and reporting
- Budget management
- Azure Advisor cost recommendations
- Reservation recommendations
- Cost anomaly detection
"""

import logging
import sys
from contextlib import asynccontextmanager
from typing import AsyncIterator

from mcp.server.fastmcp import FastMCP

from .config import MCPConfig
from .auth import AzureAuthManager
from .tools import (
    register_cost_analysis_tools,
    register_budget_tools,
    register_advisor_tools,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stderr)],
)
logger = logging.getLogger(__name__)

# Load configuration
config = MCPConfig.from_env()

# Validate configuration
validation_errors = config.validate()
if validation_errors:
    for error in validation_errors:
        logger.warning(f"Configuration warning: {error}")


@asynccontextmanager
async def server_lifespan(mcp: FastMCP) -> AsyncIterator[dict]:
    """
    Manage server lifecycle - initialize and cleanup Azure clients.
    
    Yields:
        Context dictionary with initialized auth manager
    """
    logger.info(f"Starting {config.server.name}...")

    # Initialize Azure auth manager
    auth_manager = AzureAuthManager(config.azure)

    # Validate credentials on startup
    success, message = await auth_manager.validate_credential()
    if not success:
        logger.error(f"Azure authentication failed: {message}")
        logger.error("Server starting without Azure connection - tools will fail")
    else:
        logger.info("Azure authentication validated successfully")

        # List accessible subscriptions
        try:
            subscriptions = await auth_manager.list_subscriptions()
            logger.info(f"Accessible subscriptions: {len(subscriptions)}")
            for sub in subscriptions[:5]:  # Log first 5
                logger.info(f"  - {sub['name']} ({sub['id']})")
        except Exception as e:
            logger.warning(f"Could not list subscriptions: {e}")

    # Yield context for tools to access
    yield {"auth_manager": auth_manager, "config": config}

    # Cleanup
    logger.info("Shutting down server...")
    auth_manager.close()


# Create FastMCP server instance
mcp = FastMCP(
    name=config.server.name,
    instructions="""
    Azure FinOps MCP Server - Cost Management for AI Agents

    This server provides tools for Azure cost analysis, budget management,
    and optimization recommendations.

    Available capabilities:
    - Query costs by subscription, service, resource group, or tags
    - Manage budgets with alerts
    - Get Azure Advisor cost recommendations
    - View VM rightsizing suggestions
    - Get reservation purchase recommendations

    Authentication is configured via environment variables. Use
    AZURE_AUTH_METHOD to select the authentication method (default,
    service_principal, azure_cli, managed_identity).
    """,
    lifespan=server_lifespan,
)


# Create auth manager for tool registration (tools get fresh instance via lifespan)
_auth_manager = AzureAuthManager(config.azure)

# Register all tools
register_cost_analysis_tools(mcp, _auth_manager)
register_budget_tools(mcp, _auth_manager)
register_advisor_tools(mcp, _auth_manager)


# ============================================================================
# Additional Utility Tools
# ============================================================================


@mcp.tool()
async def list_subscriptions() -> dict:
    """
    List all Azure subscriptions accessible with current credentials.

    Returns:
        List of subscriptions with ID, name, and state
    """
    auth_manager = AzureAuthManager(config.azure)
    try:
        subscriptions = await auth_manager.list_subscriptions()
        return {
            "count": len(subscriptions),
            "subscriptions": subscriptions,
        }
    except Exception as e:
        logger.error(f"Failed to list subscriptions: {e}")
        return {
            "error": str(e),
            "message": "Failed to list subscriptions. Check authentication configuration.",
        }


@mcp.tool()
async def get_auth_status() -> dict:
    """
    Check current Azure authentication status and configuration.

    Returns:
        Authentication status and configuration details
    """
    auth_manager = AzureAuthManager(config.azure)
    success, message = await auth_manager.validate_credential()

    return {
        "authenticated": success,
        "message": message,
        "auth_method": config.azure.auth_method.value,
        "default_subscription": config.azure.subscription_id,
        "tenant_id": config.azure.tenant_id[:8] + "..." if config.azure.tenant_id else None,
    }


# ============================================================================
# Entry Point
# ============================================================================


def main():
    """Main entry point for the MCP server."""
    logger.info(f"Initializing {config.server.name}")
    logger.info(f"Auth method: {config.azure.auth_method.value}")
    logger.info(f"Default subscription: {config.azure.subscription_id or 'Not set'}")

    # Run the server (stdio transport by default)
    mcp.run()


if __name__ == "__main__":
    main()
