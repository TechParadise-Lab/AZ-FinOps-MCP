"""Budget management tools for Azure Cost Management."""

import logging
from datetime import datetime
from typing import Optional, Literal

from pydantic import BaseModel, Field

from ..auth import AzureAuthManager

logger = logging.getLogger(__name__)


# ============================================================================
# Response Models
# ============================================================================


class BudgetAlert(BaseModel):
    """Budget alert threshold configuration."""

    threshold_percentage: float = Field(description="Alert threshold as percentage (0-100)")
    contact_emails: list[str] = Field(description="Email addresses for notifications")
    contact_roles: list[str] = Field(default=[], description="Roles to notify")


class BudgetSummary(BaseModel):
    """Budget summary information."""

    name: str = Field(description="Budget name")
    amount: float = Field(description="Budget amount")
    time_grain: str = Field(description="Budget period (Monthly, Quarterly, Annually)")
    current_spend: float = Field(description="Current spend in this period")
    forecasted_spend: Optional[float] = Field(description="Forecasted spend for period")
    percentage_used: float = Field(description="Percentage of budget used")
    start_date: str = Field(description="Budget start date")
    end_date: Optional[str] = Field(description="Budget end date")
    category: str = Field(description="Budget category (Cost)")
    scope: str = Field(description="Budget scope")


class BudgetListResponse(BaseModel):
    """Response for list budgets."""

    budgets: list[BudgetSummary] = Field(description="List of budgets")
    count: int = Field(description="Number of budgets")


class BudgetCreateResponse(BaseModel):
    """Response for budget creation."""

    success: bool = Field(description="Whether creation was successful")
    name: str = Field(description="Created budget name")
    message: str = Field(description="Status message")


# ============================================================================
# Tool Registration
# ============================================================================


def register_budget_tools(mcp, auth_manager: AzureAuthManager):
    """Register budget management tools with the MCP server."""

    @mcp.tool()
    async def list_budgets(
        subscription_id: Optional[str] = None,
        resource_group: Optional[str] = None,
    ) -> BudgetListResponse:
        """
        List all budgets for a subscription or resource group.

        Args:
            subscription_id: Azure subscription ID (uses default if not specified)
            resource_group: Optional resource group name to filter budgets

        Returns:
            List of budgets with current spend and status
        """
        sub_id = subscription_id or auth_manager.config.subscription_id
        if not sub_id:
            raise ValueError("subscription_id required - no default configured")

        client = auth_manager.get_consumption_client(sub_id)

        if resource_group:
            scope = f"/subscriptions/{sub_id}/resourceGroups/{resource_group}"
        else:
            scope = f"/subscriptions/{sub_id}"

        budgets_list = []
        try:
            for budget in client.budgets.list(scope=scope):
                current_spend = 0.0
                forecasted = None

                # Get current spend from budget
                if budget.current_spend:
                    current_spend = budget.current_spend.amount or 0.0

                if budget.forecast_spend:
                    forecasted = budget.forecast_spend.amount

                percentage = (current_spend / budget.amount * 100) if budget.amount > 0 else 0

                budgets_list.append(
                    BudgetSummary(
                        name=budget.name,
                        amount=budget.amount,
                        time_grain=str(budget.time_grain) if budget.time_grain else "Monthly",
                        current_spend=round(current_spend, 2),
                        forecasted_spend=round(forecasted, 2) if forecasted else None,
                        percentage_used=round(percentage, 2),
                        start_date=budget.time_period.start_date.isoformat() if budget.time_period else "",
                        end_date=budget.time_period.end_date.isoformat() if budget.time_period and budget.time_period.end_date else None,
                        category=str(budget.category) if budget.category else "Cost",
                        scope=scope,
                    )
                )
        except Exception as e:
            logger.warning(f"Error listing budgets: {e}")
            # Return empty list if no budgets or permission issue
            pass

        return BudgetListResponse(budgets=budgets_list, count=len(budgets_list))

    @mcp.tool()
    async def get_budget(
        budget_name: str,
        subscription_id: Optional[str] = None,
        resource_group: Optional[str] = None,
    ) -> BudgetSummary:
        """
        Get details for a specific budget.

        Args:
            budget_name: Name of the budget
            subscription_id: Azure subscription ID (uses default if not specified)
            resource_group: Optional resource group name

        Returns:
            Detailed budget information including spend and forecast
        """
        sub_id = subscription_id or auth_manager.config.subscription_id
        if not sub_id:
            raise ValueError("subscription_id required - no default configured")

        client = auth_manager.get_consumption_client(sub_id)

        if resource_group:
            scope = f"/subscriptions/{sub_id}/resourceGroups/{resource_group}"
        else:
            scope = f"/subscriptions/{sub_id}"

        budget = client.budgets.get(scope=scope, budget_name=budget_name)

        current_spend = 0.0
        forecasted = None

        if budget.current_spend:
            current_spend = budget.current_spend.amount or 0.0

        if budget.forecast_spend:
            forecasted = budget.forecast_spend.amount

        percentage = (current_spend / budget.amount * 100) if budget.amount > 0 else 0

        return BudgetSummary(
            name=budget.name,
            amount=budget.amount,
            time_grain=str(budget.time_grain) if budget.time_grain else "Monthly",
            current_spend=round(current_spend, 2),
            forecasted_spend=round(forecasted, 2) if forecasted else None,
            percentage_used=round(percentage, 2),
            start_date=budget.time_period.start_date.isoformat() if budget.time_period else "",
            end_date=budget.time_period.end_date.isoformat() if budget.time_period and budget.time_period.end_date else None,
            category=str(budget.category) if budget.category else "Cost",
            scope=scope,
        )

    @mcp.tool()
    async def create_budget(
        budget_name: str,
        amount: float,
        subscription_id: Optional[str] = None,
        resource_group: Optional[str] = None,
        time_grain: Literal["Monthly", "Quarterly", "Annually"] = "Monthly",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        alert_thresholds: Optional[list[int]] = None,
        alert_emails: Optional[list[str]] = None,
    ) -> BudgetCreateResponse:
        """
        Create a new budget for cost monitoring.

        Args:
            budget_name: Name for the budget (must be unique within scope)
            amount: Budget amount in the subscription's currency
            subscription_id: Azure subscription ID (uses default if not specified)
            resource_group: Optional resource group to scope the budget
            time_grain: Budget period - Monthly, Quarterly, or Annually
            start_date: Budget start date (YYYY-MM-DD), defaults to first of current month
            end_date: Budget end date (YYYY-MM-DD), optional
            alert_thresholds: List of percentage thresholds for alerts (e.g., [50, 80, 100])
            alert_emails: Email addresses to notify when thresholds are exceeded

        Returns:
            Status of budget creation
        """
        from azure.mgmt.consumption.models import (
            Budget,
            BudgetTimePeriod,
            TimeGrainType,
            CategoryType,
            Notification,
            ThresholdType,
            OperatorType,
        )

        sub_id = subscription_id or auth_manager.config.subscription_id
        if not sub_id:
            raise ValueError("subscription_id required - no default configured")

        client = auth_manager.get_consumption_client(sub_id)

        if resource_group:
            scope = f"/subscriptions/{sub_id}/resourceGroups/{resource_group}"
        else:
            scope = f"/subscriptions/{sub_id}"

        # Parse dates
        if start_date:
            start = datetime.fromisoformat(start_date)
        else:
            now = datetime.utcnow()
            start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        end = datetime.fromisoformat(end_date) if end_date else None

        # Build notifications
        notifications = {}
        if alert_thresholds and alert_emails:
            for threshold in alert_thresholds:
                notification_key = f"Threshold_{threshold}"
                notifications[notification_key] = Notification(
                    enabled=True,
                    operator=OperatorType.GREATER_THAN_OR_EQUAL_TO,
                    threshold=threshold,
                    threshold_type=ThresholdType.ACTUAL,
                    contact_emails=alert_emails,
                )

        # Create budget
        budget = Budget(
            category=CategoryType.COST,
            amount=amount,
            time_grain=TimeGrainType(time_grain.upper()),
            time_period=BudgetTimePeriod(
                start_date=start,
                end_date=end,
            ),
            notifications=notifications if notifications else None,
        )

        try:
            client.budgets.create_or_update(
                scope=scope,
                budget_name=budget_name,
                parameters=budget,
            )
            return BudgetCreateResponse(
                success=True,
                name=budget_name,
                message=f"Budget '{budget_name}' created successfully with amount {amount}",
            )
        except Exception as e:
            logger.error(f"Failed to create budget: {e}")
            return BudgetCreateResponse(
                success=False,
                name=budget_name,
                message=f"Failed to create budget: {str(e)}",
            )

    @mcp.tool()
    async def delete_budget(
        budget_name: str,
        subscription_id: Optional[str] = None,
        resource_group: Optional[str] = None,
    ) -> dict:
        """
        Delete an existing budget.

        Args:
            budget_name: Name of the budget to delete
            subscription_id: Azure subscription ID (uses default if not specified)
            resource_group: Optional resource group name

        Returns:
            Status of budget deletion
        """
        sub_id = subscription_id or auth_manager.config.subscription_id
        if not sub_id:
            raise ValueError("subscription_id required - no default configured")

        client = auth_manager.get_consumption_client(sub_id)

        if resource_group:
            scope = f"/subscriptions/{sub_id}/resourceGroups/{resource_group}"
        else:
            scope = f"/subscriptions/{sub_id}"

        try:
            client.budgets.delete(scope=scope, budget_name=budget_name)
            return {
                "success": True,
                "message": f"Budget '{budget_name}' deleted successfully",
            }
        except Exception as e:
            logger.error(f"Failed to delete budget: {e}")
            return {
                "success": False,
                "message": f"Failed to delete budget: {str(e)}",
            }

    logger.info("Budget management tools registered")
