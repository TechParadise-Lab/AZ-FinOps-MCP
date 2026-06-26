"""Cost analysis tools for Azure Cost Management."""

import logging
from datetime import datetime, timedelta
from typing import Optional, Literal

from pydantic import BaseModel, Field
from azure.mgmt.costmanagement.models import (
    QueryDefinition,
    QueryDataset,
    QueryAggregation,
    QueryGrouping,
    QueryTimePeriod,
    ExportType,
    TimeframeType,
    GranularityType,
)

from ..auth import AzureAuthManager

logger = logging.getLogger(__name__)


# ============================================================================
# Response Models
# ============================================================================


class CostSummary(BaseModel):
    """Cost summary response."""

    total_cost: float = Field(description="Total cost in the billing currency")
    currency: str = Field(description="Currency code (e.g., USD)")
    time_period: str = Field(description="Time period covered")
    granularity: str = Field(description="Data granularity")
    subscription_id: str = Field(description="Azure subscription ID")


class CostBreakdownItem(BaseModel):
    """Single item in a cost breakdown."""

    name: str = Field(description="Name of the dimension (service, resource group, etc.)")
    cost: float = Field(description="Cost amount")
    currency: str = Field(description="Currency code")
    percentage: float = Field(description="Percentage of total cost")


class CostBreakdown(BaseModel):
    """Cost breakdown by dimension."""

    total_cost: float = Field(description="Total cost")
    currency: str = Field(description="Currency code")
    time_period: str = Field(description="Time period covered")
    group_by: str = Field(description="Dimension used for grouping")
    items: list[CostBreakdownItem] = Field(description="Cost breakdown items")


class DailyCostTrend(BaseModel):
    """Daily cost data point."""

    date: str = Field(description="Date (YYYY-MM-DD)")
    cost: float = Field(description="Cost for the day")
    currency: str = Field(description="Currency code")


class CostTrendResponse(BaseModel):
    """Cost trend over time."""

    total_cost: float = Field(description="Total cost for the period")
    currency: str = Field(description="Currency code")
    daily_costs: list[DailyCostTrend] = Field(description="Daily cost breakdown")


# ============================================================================
# Helper Functions
# ============================================================================


def _get_time_period(
    time_period: str, start_date: Optional[str] = None, end_date: Optional[str] = None
) -> tuple[datetime, datetime]:
    """
    Convert time period string to start/end dates.
    
    Args:
        time_period: Predefined period or 'custom' for custom dates
        start_date: Start date in YYYY-MM-DD format (required if time_period is 'custom')
        end_date: End date in YYYY-MM-DD format (required if time_period is 'custom')
    """
    now = datetime.utcnow()

    # Handle custom date range
    if time_period == "custom" or (start_date and end_date):
        if not start_date or not end_date:
            raise ValueError("start_date and end_date required when time_period is 'custom'")
        # Parse dates - support both YYYY-MM-DD and ISO format
        start = datetime.fromisoformat(start_date.replace('Z', '+00:00').split('T')[0])
        end = datetime.fromisoformat(end_date.replace('Z', '+00:00').split('T')[0])
        # Set end to end of day
        end = end.replace(hour=23, minute=59, second=59)
        return start, end

    match time_period:
        case "last_7_days":
            return now - timedelta(days=7), now
        case "last_30_days":
            return now - timedelta(days=30), now
        case "last_90_days":
            return now - timedelta(days=90), now
        case "month_to_date":
            return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0), now
        case "last_month":
            first_of_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            last_month_end = first_of_month - timedelta(days=1)
            last_month_start = last_month_end.replace(day=1)
            return last_month_start, last_month_end
        case "year_to_date":
            return now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0), now
        case _:
            # Default to last 30 days
            return now - timedelta(days=30), now


def _parse_query_result(result) -> tuple[float, str, list[dict]]:
    """Parse Cost Management query result."""
    total_cost = 0.0
    currency = "USD"
    rows = []

    if result.rows:
        for row in result.rows:
            # Row format depends on query - typically [cost, currency, ...]
            if len(row) >= 2:
                cost = float(row[0]) if row[0] else 0.0
                total_cost += cost
                if len(row) > 1 and row[1]:
                    currency = str(row[1])
                rows.append(row)

    return total_cost, currency, rows


# ============================================================================
# Tool Registration
# ============================================================================


def register_cost_analysis_tools(mcp, auth_manager: AzureAuthManager):
    """Register cost analysis tools with the MCP server."""

    @mcp.tool()
    async def get_cost_summary(
        subscription_id: Optional[str] = None,
        time_period: Literal[
            "last_7_days", "last_30_days", "last_90_days", "month_to_date", "last_month", "year_to_date", "custom"
        ] = "last_30_days",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        granularity: Literal["Daily", "Monthly", "None"] = "None",
    ) -> CostSummary:
        """
        Get aggregated cost summary for an Azure subscription.

        Args:
            subscription_id: Azure subscription ID (uses default if not specified)
            time_period: Time range for cost data (use 'custom' with start_date/end_date)
            start_date: Start date in YYYY-MM-DD format (required if time_period is 'custom')
            end_date: End date in YYYY-MM-DD format (required if time_period is 'custom')
            granularity: Level of detail (Daily, Monthly, or None for total)

        Returns:
            Cost summary with total cost, currency, and period information
        """
        sub_id = subscription_id or auth_manager.config.subscription_id
        if not sub_id:
            raise ValueError("subscription_id required - no default configured")

        client = auth_manager.get_cost_management_client(sub_id)
        start, end = _get_time_period(time_period, start_date, end_date)

        scope = f"/subscriptions/{sub_id}"

        # Build query
        query = QueryDefinition(
            type=ExportType.ACTUAL_COST,
            timeframe=TimeframeType.CUSTOM,
            time_period=QueryTimePeriod(from_property=start, to=end),
            dataset=QueryDataset(
                granularity=GranularityType(granularity.upper()) if granularity != "None" else None,
                aggregation={
                    "totalCost": QueryAggregation(name="Cost", function="Sum"),
                },
            ),
        )

        result = client.query.usage(scope=scope, parameters=query)
        total_cost, currency, _ = _parse_query_result(result)

        return CostSummary(
            total_cost=round(total_cost, 2),
            currency=currency,
            time_period=f"{start.date()} to {end.date()}",
            granularity=granularity,
            subscription_id=sub_id,
        )

    @mcp.tool()
    async def get_cost_by_service(
        subscription_id: Optional[str] = None,
        time_period: Literal[
            "last_7_days", "last_30_days", "last_90_days", "month_to_date", "last_month", "custom"
        ] = "last_30_days",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        top_n: int = 10,
    ) -> CostBreakdown:
        """
        Get cost breakdown by Azure service (ServiceName dimension).

        Args:
            subscription_id: Azure subscription ID (uses default if not specified)
            time_period: Time range for cost data (use 'custom' with start_date/end_date)
            start_date: Start date in YYYY-MM-DD format (required if time_period is 'custom')
            end_date: End date in YYYY-MM-DD format (required if time_period is 'custom')
            top_n: Number of top services to return (default 10)

        Returns:
            Cost breakdown with services sorted by cost descending
        """
        sub_id = subscription_id or auth_manager.config.subscription_id
        if not sub_id:
            raise ValueError("subscription_id required - no default configured")

        client = auth_manager.get_cost_management_client(sub_id)
        start, end = _get_time_period(time_period, start_date, end_date)

        scope = f"/subscriptions/{sub_id}"

        query = QueryDefinition(
            type=ExportType.ACTUAL_COST,
            timeframe=TimeframeType.CUSTOM,
            time_period=QueryTimePeriod(from_property=start, to=end),
            dataset=QueryDataset(
                aggregation={
                    "totalCost": QueryAggregation(name="Cost", function="Sum"),
                },
                grouping=[
                    QueryGrouping(type="Dimension", name="ServiceName"),
                ],
            ),
        )

        result = client.query.usage(scope=scope, parameters=query)
        total_cost, currency, rows = _parse_query_result(result)

        # Parse rows: [cost, currency, service_name]
        items = []
        for row in rows:
            if len(row) >= 3:
                cost = float(row[0]) if row[0] else 0.0
                service_name = str(row[2]) if row[2] else "Unknown"
                percentage = (cost / total_cost * 100) if total_cost > 0 else 0
                items.append(
                    CostBreakdownItem(
                        name=service_name,
                        cost=round(cost, 2),
                        currency=currency,
                        percentage=round(percentage, 2),
                    )
                )

        # Sort by cost descending and take top N
        items.sort(key=lambda x: x.cost, reverse=True)
        items = items[:top_n]

        return CostBreakdown(
            total_cost=round(total_cost, 2),
            currency=currency,
            time_period=f"{start.date()} to {end.date()}",
            group_by="ServiceName",
            items=items,
        )

    @mcp.tool()
    async def get_cost_by_resource_group(
        subscription_id: Optional[str] = None,
        time_period: Literal[
            "last_7_days", "last_30_days", "last_90_days", "month_to_date", "last_month", "custom"
        ] = "last_30_days",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        top_n: int = 10,
    ) -> CostBreakdown:
        """
        Get cost breakdown by resource group.

        Args:
            subscription_id: Azure subscription ID (uses default if not specified)
            time_period: Time range for cost data (use 'custom' with start_date/end_date)
            start_date: Start date in YYYY-MM-DD format (required if time_period is 'custom')
            end_date: End date in YYYY-MM-DD format (required if time_period is 'custom')
            top_n: Number of top resource groups to return (default 10)

        Returns:
            Cost breakdown with resource groups sorted by cost descending
        """
        sub_id = subscription_id or auth_manager.config.subscription_id
        if not sub_id:
            raise ValueError("subscription_id required - no default configured")

        client = auth_manager.get_cost_management_client(sub_id)
        start, end = _get_time_period(time_period, start_date, end_date)

        scope = f"/subscriptions/{sub_id}"

        query = QueryDefinition(
            type=ExportType.ACTUAL_COST,
            timeframe=TimeframeType.CUSTOM,
            time_period=QueryTimePeriod(from_property=start, to=end),
            dataset=QueryDataset(
                aggregation={
                    "totalCost": QueryAggregation(name="Cost", function="Sum"),
                },
                grouping=[
                    QueryGrouping(type="Dimension", name="ResourceGroup"),
                ],
            ),
        )

        result = client.query.usage(scope=scope, parameters=query)
        total_cost, currency, rows = _parse_query_result(result)

        items = []
        for row in rows:
            if len(row) >= 3:
                cost = float(row[0]) if row[0] else 0.0
                rg_name = str(row[2]) if row[2] else "Unassigned"
                percentage = (cost / total_cost * 100) if total_cost > 0 else 0
                items.append(
                    CostBreakdownItem(
                        name=rg_name,
                        cost=round(cost, 2),
                        currency=currency,
                        percentage=round(percentage, 2),
                    )
                )

        items.sort(key=lambda x: x.cost, reverse=True)
        items = items[:top_n]

        return CostBreakdown(
            total_cost=round(total_cost, 2),
            currency=currency,
            time_period=f"{start.date()} to {end.date()}",
            group_by="ResourceGroup",
            items=items,
        )

    @mcp.tool()
    async def get_cost_by_tag(
        tag_name: str,
        subscription_id: Optional[str] = None,
        time_period: Literal[
            "last_7_days", "last_30_days", "last_90_days", "month_to_date", "last_month", "custom"
        ] = "last_30_days",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        top_n: int = 10,
    ) -> CostBreakdown:
        """
        Get cost breakdown by tag value for a specific tag.

        Args:
            tag_name: Name of the tag to group by (e.g., "Environment", "CostCenter")
            subscription_id: Azure subscription ID (uses default if not specified)
            time_period: Time range for cost data (use 'custom' with start_date/end_date)
            start_date: Start date in YYYY-MM-DD format (required if time_period is 'custom')
            end_date: End date in YYYY-MM-DD format (required if time_period is 'custom')
            top_n: Number of top tag values to return (default 10)

        Returns:
            Cost breakdown with tag values sorted by cost descending
        """
        sub_id = subscription_id or auth_manager.config.subscription_id
        if not sub_id:
            raise ValueError("subscription_id required - no default configured")

        client = auth_manager.get_cost_management_client(sub_id)
        start, end = _get_time_period(time_period, start_date, end_date)

        scope = f"/subscriptions/{sub_id}"

        query = QueryDefinition(
            type=ExportType.ACTUAL_COST,
            timeframe=TimeframeType.CUSTOM,
            time_period=QueryTimePeriod(from_property=start, to=end),
            dataset=QueryDataset(
                aggregation={
                    "totalCost": QueryAggregation(name="Cost", function="Sum"),
                },
                grouping=[
                    QueryGrouping(type="Tag", name=tag_name),
                ],
            ),
        )

        result = client.query.usage(scope=scope, parameters=query)
        total_cost, currency, rows = _parse_query_result(result)

        items = []
        for row in rows:
            if len(row) >= 3:
                cost = float(row[0]) if row[0] else 0.0
                tag_value = str(row[2]) if row[2] else "Untagged"
                percentage = (cost / total_cost * 100) if total_cost > 0 else 0
                items.append(
                    CostBreakdownItem(
                        name=tag_value,
                        cost=round(cost, 2),
                        currency=currency,
                        percentage=round(percentage, 2),
                    )
                )

        items.sort(key=lambda x: x.cost, reverse=True)
        items = items[:top_n]

        return CostBreakdown(
            total_cost=round(total_cost, 2),
            currency=currency,
            time_period=f"{start.date()} to {end.date()}",
            group_by=f"Tag:{tag_name}",
            items=items,
        )

    @mcp.tool()
    async def get_daily_cost_trend(
        subscription_id: Optional[str] = None,
        time_period: Literal[
            "last_7_days", "last_30_days", "last_90_days", "custom"
        ] = "last_30_days",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> CostTrendResponse:
        """
        Get daily cost trend for visualization and analysis.

        Args:
            subscription_id: Azure subscription ID (uses default if not specified)
            time_period: Time range for cost data (use 'custom' with start_date/end_date)
            start_date: Start date in YYYY-MM-DD format (required if time_period is 'custom')
            end_date: End date in YYYY-MM-DD format (required if time_period is 'custom')

        Returns:
            Daily cost breakdown for trend analysis
        """
        sub_id = subscription_id or auth_manager.config.subscription_id
        if not sub_id:
            raise ValueError("subscription_id required - no default configured")

        client = auth_manager.get_cost_management_client(sub_id)
        start, end = _get_time_period(time_period, start_date, end_date)

        scope = f"/subscriptions/{sub_id}"

        query = QueryDefinition(
            type=ExportType.ACTUAL_COST,
            timeframe=TimeframeType.CUSTOM,
            time_period=QueryTimePeriod(from_property=start, to=end),
            dataset=QueryDataset(
                granularity=GranularityType.DAILY,
                aggregation={
                    "totalCost": QueryAggregation(name="Cost", function="Sum"),
                },
            ),
        )

        result = client.query.usage(scope=scope, parameters=query)

        total_cost = 0.0
        currency = "USD"
        daily_costs = []

        if result.rows:
            for row in result.rows:
                # Row format: [cost, currency, date]
                if len(row) >= 3:
                    cost = float(row[0]) if row[0] else 0.0
                    total_cost += cost
                    if row[1]:
                        currency = str(row[1])
                    # Date might be in various formats
                    date_val = row[2]
                    if hasattr(date_val, "strftime"):
                        date_str = date_val.strftime("%Y-%m-%d")
                    else:
                        date_str = str(date_val)[:10]

                    daily_costs.append(
                        DailyCostTrend(
                            date=date_str,
                            cost=round(cost, 2),
                            currency=currency,
                        )
                    )

        # Sort by date
        daily_costs.sort(key=lambda x: x.date)

        return CostTrendResponse(
            total_cost=round(total_cost, 2),
            currency=currency,
            daily_costs=daily_costs,
        )

    @mcp.tool()
    async def query_costs(
        scope: str,
        group_by: Optional[str] = None,
        filter_expression: Optional[str] = None,
        time_period: Literal[
            "last_7_days", "last_30_days", "last_90_days", "month_to_date", "last_month", "custom"
        ] = "last_30_days",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        granularity: Literal["Daily", "Monthly", "None"] = "None",
    ) -> dict:
        """
        Flexible cost query with custom scope, grouping, and filters.

        Args:
            scope: Azure scope (e.g., "/subscriptions/{id}", "/subscriptions/{id}/resourceGroups/{name}")
            group_by: Dimension to group by (ServiceName, ResourceGroup, ResourceType, etc.)
            filter_expression: Filter expression (currently limited support)
            time_period: Time range for cost data (use 'custom' with start_date/end_date)
            start_date: Start date in YYYY-MM-DD format (required if time_period is 'custom')
            end_date: End date in YYYY-MM-DD format (required if time_period is 'custom')
            granularity: Level of detail (Daily, Monthly, or None)

        Returns:
            Raw cost query results with flexible structure
        """
        client = auth_manager.get_cost_management_client()
        start, end = _get_time_period(time_period, start_date, end_date)

        groupings = []
        if group_by:
            # Determine if it's a tag or dimension
            if group_by.lower().startswith("tag:"):
                groupings.append(QueryGrouping(type="Tag", name=group_by[4:]))
            else:
                groupings.append(QueryGrouping(type="Dimension", name=group_by))

        query = QueryDefinition(
            type=ExportType.ACTUAL_COST,
            timeframe=TimeframeType.CUSTOM,
            time_period=QueryTimePeriod(from_property=start, to=end),
            dataset=QueryDataset(
                granularity=GranularityType(granularity.upper()) if granularity != "None" else None,
                aggregation={
                    "totalCost": QueryAggregation(name="Cost", function="Sum"),
                },
                grouping=groupings if groupings else None,
            ),
        )

        result = client.query.usage(scope=scope, parameters=query)

        # Return raw results with column info
        columns = [col.name for col in result.columns] if result.columns else []
        rows = result.rows or []

        return {
            "scope": scope,
            "time_period": f"{start.date()} to {end.date()}",
            "granularity": granularity,
            "group_by": group_by,
            "columns": columns,
            "row_count": len(rows),
            "data": [dict(zip(columns, row)) for row in rows[:100]],  # Limit to 100 rows
        }

    logger.info("Cost analysis tools registered")
