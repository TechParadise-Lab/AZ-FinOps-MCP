"""Helper functions for the FinOps MCP server."""

from datetime import datetime
from typing import Optional, Union


def format_currency(amount: float, currency: str = "USD", decimals: int = 2) -> str:
    """
    Format a currency amount for display.

    Args:
        amount: The monetary amount
        currency: Currency code (default USD)
        decimals: Number of decimal places

    Returns:
        Formatted currency string (e.g., "$1,234.56")
    """
    symbols = {
        "USD": "$",
        "EUR": "€",
        "GBP": "£",
        "JPY": "¥",
        "CAD": "C$",
        "AUD": "A$",
    }

    symbol = symbols.get(currency, currency + " ")
    formatted_amount = f"{amount:,.{decimals}f}"

    return f"{symbol}{formatted_amount}"


def parse_azure_date(
    date_value: Union[str, datetime, None]
) -> Optional[str]:
    """
    Parse Azure date values to ISO format string.

    Args:
        date_value: Date from Azure API (string or datetime)

    Returns:
        ISO formatted date string or None
    """
    if date_value is None:
        return None

    if isinstance(date_value, datetime):
        return date_value.strftime("%Y-%m-%d")

    if isinstance(date_value, str):
        # Try to parse and reformat
        try:
            # Handle various Azure date formats
            for fmt in ["%Y-%m-%dT%H:%M:%S", "%Y-%m-%d", "%Y%m%d"]:
                try:
                    dt = datetime.strptime(date_value[:len(fmt.replace("%", ""))], fmt)
                    return dt.strftime("%Y-%m-%d")
                except ValueError:
                    continue
            # Return as-is if can't parse
            return date_value[:10] if len(date_value) >= 10 else date_value
        except Exception:
            return str(date_value)

    return str(date_value)


def build_scope(
    subscription_id: str,
    resource_group: Optional[str] = None,
    management_group: Optional[str] = None,
) -> str:
    """
    Build Azure scope string for Cost Management queries.

    Args:
        subscription_id: Azure subscription ID
        resource_group: Optional resource group name
        management_group: Optional management group ID (overrides subscription)

    Returns:
        Azure scope string
    """
    if management_group:
        return f"/providers/Microsoft.Management/managementGroups/{management_group}"

    if resource_group:
        return f"/subscriptions/{subscription_id}/resourceGroups/{resource_group}"

    return f"/subscriptions/{subscription_id}"


def extract_resource_name(resource_id: str) -> str:
    """
    Extract the resource name from an Azure resource ID.

    Args:
        resource_id: Full Azure resource ID

    Returns:
        Resource name (last segment)
    """
    if not resource_id:
        return "Unknown"

    parts = resource_id.rstrip("/").split("/")
    return parts[-1] if parts else "Unknown"


def calculate_percentage(part: float, total: float) -> float:
    """
    Calculate percentage safely.

    Args:
        part: The portion
        total: The whole

    Returns:
        Percentage value (0-100)
    """
    if total == 0:
        return 0.0
    return round((part / total) * 100, 2)
