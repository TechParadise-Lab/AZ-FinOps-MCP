"""Azure authentication manager with multiple credential support."""

import logging
import os
import ssl
import urllib3
from typing import Optional

from azure.core.credentials import TokenCredential
from azure.core.pipeline.policies import HttpLoggingPolicy
from azure.identity import (
    AzureCliCredential,
    CertificateCredential,
    ClientSecretCredential,
    DefaultAzureCredential,
    InteractiveBrowserCredential,
    ManagedIdentityCredential,
)
from azure.mgmt.costmanagement import CostManagementClient
from azure.mgmt.advisor import AdvisorManagementClient
from azure.mgmt.consumption import ConsumptionManagementClient
from azure.mgmt.subscription import SubscriptionClient

from ..config import AzureConfig, AuthMethod

logger = logging.getLogger(__name__)

# Check if SSL verification should be disabled (for corporate proxy environments)
DISABLE_SSL_VERIFICATION = os.environ.get("AZURE_CLI_DISABLE_CONNECTION_VERIFICATION", "").lower() in ("1", "true", "yes")

if DISABLE_SSL_VERIFICATION:
    # Suppress SSL warnings when verification is disabled
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    logger.warning("SSL verification is disabled - this should only be used in trusted corporate environments")


class AzureAuthManager:
    """Manages Azure authentication and SDK client initialization."""

    def __init__(self, config: AzureConfig):
        """Initialize auth manager with configuration."""
        self.config = config
        self._credential: Optional[TokenCredential] = None
        self._cost_client: Optional[CostManagementClient] = None
        self._advisor_client: Optional[AdvisorManagementClient] = None
        self._consumption_client: Optional[ConsumptionManagementClient] = None
        self._subscription_client: Optional[SubscriptionClient] = None

    def get_credential(self) -> TokenCredential:
        """Get or create Azure credential based on configured auth method."""
        if self._credential is not None:
            return self._credential

        logger.info(f"Initializing Azure credential with method: {self.config.auth_method}")

        match self.config.auth_method:
            case AuthMethod.SERVICE_PRINCIPAL:
                if not self.config.tenant_id or not self.config.client_id or not self.config.client_secret:
                    raise ValueError("SERVICE_PRINCIPAL auth requires tenant_id, client_id, and client_secret")
                self._credential = ClientSecretCredential(
                    tenant_id=self.config.tenant_id,
                    client_id=self.config.client_id,
                    client_secret=self.config.client_secret,
                )

            case AuthMethod.CERTIFICATE:
                if not self.config.tenant_id or not self.config.client_id:
                    raise ValueError("CERTIFICATE auth requires tenant_id and client_id")
                self._credential = CertificateCredential(
                    tenant_id=self.config.tenant_id,
                    client_id=self.config.client_id,
                    certificate_path=self.config.certificate_path,
                    password=self.config.certificate_password,
                )

            case AuthMethod.AZURE_CLI:
                self._credential = AzureCliCredential()

            case AuthMethod.MANAGED_IDENTITY:
                # Use client_id for user-assigned MI, None for system-assigned
                self._credential = ManagedIdentityCredential(
                    client_id=self.config.client_id if self.config.client_id else None
                )

            case AuthMethod.INTERACTIVE:
                self._credential = InteractiveBrowserCredential(
                    tenant_id=self.config.tenant_id,
                    client_id=self.config.client_id,
                )

            case AuthMethod.DEFAULT | _:
                # DefaultAzureCredential chains multiple methods
                self._credential = DefaultAzureCredential(
                    exclude_interactive_browser_credential=True,
                    exclude_visual_studio_code_credential=True,
                )

        return self._credential

    async def validate_credential(self) -> tuple[bool, str]:
        """
        Validate credential by attempting to get a token.
        
        Returns:
            Tuple of (success, message)
        """
        try:
            credential = self.get_credential()
            # Try to get a token for Azure Resource Manager
            token = credential.get_token("https://management.azure.com/.default")
            if token:
                logger.info("Azure credential validated successfully")
                return True, "Authentication successful"
        except Exception as e:
            error_msg = f"Authentication failed: {str(e)}"
            logger.error(error_msg)
            return False, error_msg

        return False, "Failed to acquire token"

    def get_cost_management_client(
        self, subscription_id: Optional[str] = None
    ) -> CostManagementClient:
        """Get Cost Management client."""
        if self._cost_client is None or subscription_id:
            sub_id = subscription_id or self.config.subscription_id
            if not sub_id:
                raise ValueError("subscription_id is required for Cost Management client")
            kwargs = {}
            if DISABLE_SSL_VERIFICATION:
                kwargs["connection_verify"] = False
            self._cost_client = CostManagementClient(
                credential=self.get_credential(),
                subscription_id=sub_id,
                **kwargs
            )
        return self._cost_client

    def get_advisor_client(
        self, subscription_id: Optional[str] = None
    ) -> AdvisorManagementClient:
        """Get Advisor client for recommendations."""
        if self._advisor_client is None or subscription_id:
            sub_id = subscription_id or self.config.subscription_id
            if not sub_id:
                raise ValueError("subscription_id is required for Advisor client")
            kwargs = {}
            if DISABLE_SSL_VERIFICATION:
                kwargs["connection_verify"] = False
            self._advisor_client = AdvisorManagementClient(
                credential=self.get_credential(),
                subscription_id=sub_id,
                **kwargs
            )
        return self._advisor_client

    def get_consumption_client(
        self, subscription_id: Optional[str] = None
    ) -> ConsumptionManagementClient:
        """Get Consumption client for budgets and usage."""
        if self._consumption_client is None or subscription_id:
            sub_id = subscription_id or self.config.subscription_id
            if not sub_id:
                raise ValueError("subscription_id is required for Consumption client")
            kwargs = {}
            if DISABLE_SSL_VERIFICATION:
                kwargs["connection_verify"] = False
            self._consumption_client = ConsumptionManagementClient(
                credential=self.get_credential(),
                subscription_id=sub_id,
                **kwargs
            )
        return self._consumption_client

    def get_subscription_client(self) -> SubscriptionClient:
        """Get Subscription client for listing subscriptions."""
        if self._subscription_client is None:
            kwargs = {}
            if DISABLE_SSL_VERIFICATION:
                kwargs["connection_verify"] = False
            self._subscription_client = SubscriptionClient(
                credential=self.get_credential(),
                **kwargs
            )
        return self._subscription_client

    async def list_subscriptions(self) -> list[dict]:
        """List accessible subscriptions."""
        client = self.get_subscription_client()
        subscriptions = []
        for sub in client.subscriptions.list():
            subscriptions.append({
                "id": sub.subscription_id,
                "name": sub.display_name,
                "state": sub.state,
            })
        return subscriptions

    def close(self):
        """Clean up resources."""
        self._credential = None
        self._cost_client = None
        self._advisor_client = None
        self._consumption_client = None
        self._subscription_client = None
        logger.info("Azure auth manager resources cleaned up")
