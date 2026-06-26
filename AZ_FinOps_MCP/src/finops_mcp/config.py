"""Configuration management for Azure FinOps MCP Server."""

import os
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from dotenv import load_dotenv


class AuthMethod(str, Enum):
    """Supported Azure authentication methods."""

    DEFAULT = "default"
    SERVICE_PRINCIPAL = "service_principal"
    CERTIFICATE = "certificate"
    AZURE_CLI = "azure_cli"
    MANAGED_IDENTITY = "managed_identity"
    INTERACTIVE = "interactive"


@dataclass
class AzureConfig:
    """Azure authentication and scope configuration."""

    tenant_id: Optional[str] = None
    client_id: Optional[str] = None
    client_secret: Optional[str] = None
    certificate_path: Optional[str] = None
    certificate_password: Optional[str] = None
    subscription_id: Optional[str] = None
    billing_account_id: Optional[str] = None
    auth_method: AuthMethod = AuthMethod.AZURE_CLI  # Default to Azure CLI for VS Code users

    def validate(self) -> list[str]:
        """Validate configuration and return list of errors."""
        errors = []

        if self.auth_method == AuthMethod.SERVICE_PRINCIPAL:
            if not self.tenant_id:
                errors.append("AZURE_TENANT_ID required for service principal auth")
            if not self.client_id:
                errors.append("AZURE_CLIENT_ID required for service principal auth")
            if not self.client_secret:
                errors.append("AZURE_CLIENT_SECRET required for service principal auth")

        elif self.auth_method == AuthMethod.CERTIFICATE:
            if not self.tenant_id:
                errors.append("AZURE_TENANT_ID required for certificate auth")
            if not self.client_id:
                errors.append("AZURE_CLIENT_ID required for certificate auth")
            if not self.certificate_path:
                errors.append("AZURE_CLIENT_CERTIFICATE_PATH required for certificate auth")

        return errors


@dataclass
class ServerConfig:
    """MCP Server configuration."""

    name: str = "Custom Az FinOps MCP"
    log_level: str = "INFO"
    debug: bool = False
    cache_enabled: bool = True
    cache_ttl_seconds: int = 300


@dataclass
class MCPConfig:
    """Complete MCP configuration."""

    azure: AzureConfig = field(default_factory=AzureConfig)
    server: ServerConfig = field(default_factory=ServerConfig)

    @classmethod
    def from_env(cls, env_file: Optional[str] = None) -> "MCPConfig":
        """Load configuration from environment variables."""
        if env_file:
            load_dotenv(env_file)
        else:
            load_dotenv()

        # Parse auth method - defaults to azure_cli for VS Code integration
        auth_method_str = os.getenv("AZURE_AUTH_METHOD", "azure_cli").lower()
        try:
            auth_method = AuthMethod(auth_method_str)
        except ValueError:
            auth_method = AuthMethod.AZURE_CLI

        azure_config = AzureConfig(
            tenant_id=os.getenv("AZURE_TENANT_ID"),
            client_id=os.getenv("AZURE_CLIENT_ID"),
            client_secret=os.getenv("AZURE_CLIENT_SECRET"),
            certificate_path=os.getenv("AZURE_CLIENT_CERTIFICATE_PATH"),
            certificate_password=os.getenv("AZURE_CLIENT_CERTIFICATE_PASSWORD"),
            subscription_id=os.getenv("AZURE_SUBSCRIPTION_ID"),
            billing_account_id=os.getenv("AZURE_BILLING_ACCOUNT_ID"),
            auth_method=auth_method,
        )

        server_config = ServerConfig(
            name=os.getenv("MCP_SERVER_NAME", "Custom Az FinOps MCP"),
            log_level=os.getenv("MCP_LOG_LEVEL", "INFO"),
            debug=os.getenv("MCP_DEBUG", "false").lower() == "true",
            cache_enabled=os.getenv("CACHE_ENABLED", "true").lower() == "true",
            cache_ttl_seconds=int(os.getenv("CACHE_TTL_SECONDS", "300")),
        )

        return cls(azure=azure_config, server=server_config)

    def validate(self) -> list[str]:
        """Validate all configuration and return errors."""
        errors = self.azure.validate()

        if not self.azure.subscription_id:
            errors.append(
                "AZURE_SUBSCRIPTION_ID recommended - tools will require explicit subscription_id"
            )

        return errors
