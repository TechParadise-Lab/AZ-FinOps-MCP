"""Tests for cost analysis tools."""

import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from datetime import datetime

from finops_mcp.config import MCPConfig, AzureConfig, AuthMethod
from finops_mcp.auth.azure_auth import AzureAuthManager


class TestAzureConfig:
    """Tests for Azure configuration."""

    def test_default_config(self):
        """Test default configuration values."""
        config = AzureConfig()
        assert config.auth_method == AuthMethod.AZURE_CLI  # Default for VS Code integration
        assert config.tenant_id is None
        assert config.subscription_id is None

    def test_service_principal_validation(self):
        """Test validation for service principal auth."""
        config = AzureConfig(auth_method=AuthMethod.SERVICE_PRINCIPAL)
        errors = config.validate()
        assert len(errors) == 3  # tenant_id, client_id, client_secret required

    def test_service_principal_valid(self):
        """Test valid service principal config."""
        config = AzureConfig(
            auth_method=AuthMethod.SERVICE_PRINCIPAL,
            tenant_id="test-tenant",
            client_id="test-client",
            client_secret="test-secret",
        )
        errors = config.validate()
        assert len(errors) == 0

    def test_azure_cli_no_validation(self):
        """Test Azure CLI auth requires no special config."""
        config = AzureConfig(auth_method=AuthMethod.AZURE_CLI)
        errors = config.validate()
        assert len(errors) == 0


class TestMCPConfig:
    """Tests for MCP configuration."""

    @patch.dict("os.environ", {
        "AZURE_TENANT_ID": "test-tenant",
        "AZURE_CLIENT_ID": "test-client",
        "AZURE_CLIENT_SECRET": "test-secret",
        "AZURE_SUBSCRIPTION_ID": "test-subscription",
        "AZURE_AUTH_METHOD": "service_principal",
    })
    def test_from_env(self):
        """Test loading config from environment."""
        config = MCPConfig.from_env()
        assert config.azure.tenant_id == "test-tenant"
        assert config.azure.client_id == "test-client"
        assert config.azure.auth_method == AuthMethod.SERVICE_PRINCIPAL
        assert config.azure.subscription_id == "test-subscription"


class TestAzureAuthManager:
    """Tests for Azure authentication manager."""

    def test_init(self):
        """Test auth manager initialization."""
        config = AzureConfig()
        manager = AzureAuthManager(config)
        assert manager.config == config
        assert manager._credential is None

    def test_get_credential_default(self):
        """Test default credential creation."""
        config = AzureConfig(auth_method=AuthMethod.DEFAULT)
        manager = AzureAuthManager(config)

        with patch("finops_mcp.auth.azure_auth.DefaultAzureCredential") as mock_cred:
            mock_cred.return_value = MagicMock()
            credential = manager.get_credential()
            assert credential is not None
            mock_cred.assert_called_once()

    def test_get_credential_service_principal(self):
        """Test service principal credential creation."""
        config = AzureConfig(
            auth_method=AuthMethod.SERVICE_PRINCIPAL,
            tenant_id="test-tenant",
            client_id="test-client",
            client_secret="test-secret",
        )
        manager = AzureAuthManager(config)

        with patch("finops_mcp.auth.azure_auth.ClientSecretCredential") as mock_cred:
            mock_cred.return_value = MagicMock()
            credential = manager.get_credential()
            assert credential is not None
            mock_cred.assert_called_once_with(
                tenant_id="test-tenant",
                client_id="test-client",
                client_secret="test-secret",
            )

    def test_get_credential_azure_cli(self):
        """Test Azure CLI credential creation."""
        config = AzureConfig(auth_method=AuthMethod.AZURE_CLI)
        manager = AzureAuthManager(config)

        with patch("finops_mcp.auth.azure_auth.AzureCliCredential") as mock_cred:
            mock_cred.return_value = MagicMock()
            credential = manager.get_credential()
            assert credential is not None
            mock_cred.assert_called_once()

    def test_close(self):
        """Test cleanup method."""
        config = AzureConfig()
        manager = AzureAuthManager(config)
        manager._credential = MagicMock()
        manager._cost_client = MagicMock()

        manager.close()

        assert manager._credential is None
        assert manager._cost_client is None


class TestHelpers:
    """Tests for helper functions."""

    def test_format_currency(self):
        """Test currency formatting."""
        from finops_mcp.utils.helpers import format_currency

        assert format_currency(1234.56, "USD") == "$1,234.56"
        assert format_currency(1000, "EUR") == "€1,000.00"
        assert format_currency(99.9, "GBP", 1) == "£99.9"

    def test_parse_azure_date(self):
        """Test Azure date parsing."""
        from finops_mcp.utils.helpers import parse_azure_date

        # Datetime object
        dt = datetime(2024, 6, 15, 12, 30, 0)
        assert parse_azure_date(dt) == "2024-06-15"

        # ISO string
        assert parse_azure_date("2024-06-15T12:30:00") == "2024-06-15"

        # Date string
        assert parse_azure_date("2024-06-15") == "2024-06-15"

        # None
        assert parse_azure_date(None) is None

    def test_calculate_percentage(self):
        """Test percentage calculation."""
        from finops_mcp.utils.helpers import calculate_percentage

        assert calculate_percentage(25, 100) == 25.0
        assert calculate_percentage(1, 3) == 33.33
        assert calculate_percentage(0, 100) == 0.0
        assert calculate_percentage(50, 0) == 0.0  # Division by zero

    def test_build_scope(self):
        """Test Azure scope building."""
        from finops_mcp.utils.helpers import build_scope

        # Subscription only
        assert build_scope("sub-123") == "/subscriptions/sub-123"

        # With resource group
        assert build_scope("sub-123", resource_group="rg-test") == \
            "/subscriptions/sub-123/resourceGroups/rg-test"

        # Management group (overrides subscription)
        assert build_scope("sub-123", management_group="mg-123") == \
            "/providers/Microsoft.Management/managementGroups/mg-123"

    def test_extract_resource_name(self):
        """Test resource name extraction."""
        from finops_mcp.utils.helpers import extract_resource_name

        resource_id = "/subscriptions/sub-123/resourceGroups/rg-test/providers/Microsoft.Compute/virtualMachines/my-vm"
        assert extract_resource_name(resource_id) == "my-vm"

        assert extract_resource_name("") == "Unknown"
        assert extract_resource_name("/some/path/") == "path"


# Placeholder for integration tests
class TestCostAnalysisTools:
    """Integration tests for cost analysis tools (require Azure credentials)."""

    @pytest.mark.skip(reason="Requires Azure credentials")
    async def test_get_cost_summary(self):
        """Test getting cost summary."""
        pass

    @pytest.mark.skip(reason="Requires Azure credentials")
    async def test_get_cost_by_service(self):
        """Test cost breakdown by service."""
        pass
