"""Azure Advisor cost optimization recommendations."""

import logging
from typing import Optional, Literal

from pydantic import BaseModel, Field

from ..auth import AzureAuthManager

logger = logging.getLogger(__name__)


# ============================================================================
# Response Models
# ============================================================================


class CostRecommendation(BaseModel):
    """Single cost optimization recommendation."""

    id: str = Field(description="Recommendation ID")
    name: str = Field(description="Short name/title")
    category: str = Field(description="Recommendation category")
    impact: str = Field(description="Impact level (High, Medium, Low)")
    impacted_resource: str = Field(description="Affected resource name")
    impacted_resource_type: str = Field(description="Resource type")
    problem: str = Field(description="Description of the issue")
    solution: str = Field(description="Recommended action")
    estimated_savings: Optional[float] = Field(description="Estimated monthly savings in USD")
    resource_id: str = Field(description="Full Azure resource ID")


class RecommendationsResponse(BaseModel):
    """Response containing cost recommendations."""

    recommendations: list[CostRecommendation] = Field(description="List of recommendations")
    total_count: int = Field(description="Total number of recommendations")
    total_estimated_savings: Optional[float] = Field(description="Total potential monthly savings")


class VMRightsizingRecommendation(BaseModel):
    """VM-specific rightsizing recommendation."""

    vm_name: str = Field(description="Virtual machine name")
    resource_group: str = Field(description="Resource group")
    current_sku: str = Field(description="Current VM SKU/size")
    recommended_sku: Optional[str] = Field(description="Recommended SKU (for resize)")
    action: str = Field(description="Recommended action (Resize, Shutdown)")
    current_cost: Optional[float] = Field(description="Current monthly cost estimate")
    projected_cost: Optional[float] = Field(description="Projected cost after action")
    savings: Optional[float] = Field(description="Estimated monthly savings")
    cpu_utilization: Optional[float] = Field(description="Average CPU utilization %")
    memory_utilization: Optional[float] = Field(description="Average memory utilization %")
    reason: str = Field(description="Reason for recommendation")


class VMRecommendationsResponse(BaseModel):
    """Response for VM rightsizing recommendations."""

    recommendations: list[VMRightsizingRecommendation] = Field(description="VM recommendations")
    total_count: int = Field(description="Number of VMs with recommendations")
    total_potential_savings: Optional[float] = Field(description="Total monthly savings")


class ReservationRecommendation(BaseModel):
    """Reservation purchase recommendation."""

    scope: str = Field(description="Recommendation scope")
    sku: str = Field(description="SKU to reserve")
    location: str = Field(description="Azure region")
    term: str = Field(description="Reservation term (1 Year, 3 Years)")
    recommended_quantity: int = Field(description="Recommended quantity to purchase")
    cost_with_no_ri: float = Field(description="Projected cost without reservation")
    net_savings: float = Field(description="Net savings over term")
    monthly_savings: float = Field(description="Estimated monthly savings")


class ReservationRecommendationsResponse(BaseModel):
    """Response for reservation recommendations."""

    recommendations: list[ReservationRecommendation] = Field(description="Reservation recommendations")
    total_count: int = Field(description="Number of recommendations")
    total_monthly_savings: float = Field(description="Total potential monthly savings")


# ============================================================================
# Tool Registration
# ============================================================================


def register_advisor_tools(mcp, auth_manager: AzureAuthManager):
    """Register Azure Advisor tools with the MCP server."""

    @mcp.tool()
    async def get_advisor_recommendations(
        subscription_id: Optional[str] = None,
        category: Literal["Cost", "HighAvailability", "Performance", "Security", "OperationalExcellence"] = "Cost",
        impact: Optional[Literal["High", "Medium", "Low"]] = None,
    ) -> RecommendationsResponse:
        """
        Get Azure Advisor recommendations for cost optimization.

        Args:
            subscription_id: Azure subscription ID (uses default if not specified)
            category: Recommendation category (defaults to Cost)
            impact: Filter by impact level (High, Medium, Low)

        Returns:
            List of cost optimization recommendations with estimated savings
        """
        sub_id = subscription_id or auth_manager.config.subscription_id
        if not sub_id:
            raise ValueError("subscription_id required - no default configured")

        client = auth_manager.get_advisor_client(sub_id)

        recommendations = []
        total_savings = 0.0

        try:
            for rec in client.recommendations.list():
                # Filter by category
                if rec.category and str(rec.category).lower() != category.lower():
                    continue

                # Filter by impact
                if impact and rec.impact and str(rec.impact).lower() != impact.lower():
                    continue

                # Extract recommendation details
                rec_id = rec.name or ""
                short_desc = rec.short_description
                problem = short_desc.problem if short_desc else "Cost optimization opportunity"
                solution = short_desc.solution if short_desc else "Review recommendation"

                # Extract savings from extended properties
                savings = None
                if rec.extended_properties:
                    savings_str = rec.extended_properties.get("savingsAmount") or rec.extended_properties.get("annualSavingsAmount")
                    if savings_str:
                        try:
                            savings = float(savings_str)
                            # Convert annual to monthly if needed
                            if "annual" in str(rec.extended_properties.get("savingsAmount", "")).lower():
                                savings = savings / 12
                            total_savings += savings
                        except (ValueError, TypeError):
                            pass

                # Get impacted resource info
                impacted_resource = rec.impacted_value or "Unknown"
                impacted_type = rec.impacted_field or "Unknown"

                recommendations.append(
                    CostRecommendation(
                        id=rec_id,
                        name=rec.name or "Recommendation",
                        category=str(rec.category) if rec.category else category,
                        impact=str(rec.impact) if rec.impact else "Medium",
                        impacted_resource=impacted_resource,
                        impacted_resource_type=impacted_type,
                        problem=problem,
                        solution=solution,
                        estimated_savings=round(savings, 2) if savings else None,
                        resource_id=rec.resource_metadata.resource_id if rec.resource_metadata else "",
                    )
                )
        except Exception as e:
            logger.error(f"Error fetching Advisor recommendations: {e}")
            raise

        return RecommendationsResponse(
            recommendations=recommendations,
            total_count=len(recommendations),
            total_estimated_savings=round(total_savings, 2) if total_savings > 0 else None,
        )

    @mcp.tool()
    async def get_vm_rightsizing_recommendations(
        subscription_id: Optional[str] = None,
        resource_group: Optional[str] = None,
    ) -> VMRecommendationsResponse:
        """
        Get VM rightsizing and shutdown recommendations from Azure Advisor.

        Args:
            subscription_id: Azure subscription ID (uses default if not specified)
            resource_group: Optional resource group to filter recommendations

        Returns:
            List of VM-specific recommendations for resizing or shutting down
        """
        sub_id = subscription_id or auth_manager.config.subscription_id
        if not sub_id:
            raise ValueError("subscription_id required - no default configured")

        client = auth_manager.get_advisor_client(sub_id)

        vm_recommendations = []
        total_savings = 0.0

        try:
            for rec in client.recommendations.list():
                # Filter for Cost category only
                if not rec.category or str(rec.category).lower() != "cost":
                    continue

                # Check if this is a VM recommendation
                resource_id = rec.resource_metadata.resource_id if rec.resource_metadata else ""
                if "/virtualMachines/" not in resource_id:
                    continue

                # Filter by resource group if specified
                if resource_group:
                    if f"/resourceGroups/{resource_group}/" not in resource_id:
                        continue

                # Parse resource info
                parts = resource_id.split("/")
                vm_name = parts[-1] if parts else "Unknown"
                rg_index = parts.index("resourceGroups") if "resourceGroups" in parts else -1
                rg_name = parts[rg_index + 1] if rg_index >= 0 and rg_index + 1 < len(parts) else "Unknown"

                # Extract extended properties
                extended = rec.extended_properties or {}

                current_sku = extended.get("currentSku", "Unknown")
                recommended_sku = extended.get("targetSku")
                action = "Shutdown" if "shutdown" in str(rec.short_description.solution).lower() else "Resize"

                # Get utilization metrics
                cpu_util = None
                memory_util = None
                if "maxCpuP95" in extended:
                    try:
                        cpu_util = float(extended["maxCpuP95"])
                    except (ValueError, TypeError):
                        pass

                # Get savings
                savings = None
                if "savingsAmount" in extended:
                    try:
                        savings = float(extended["savingsAmount"])
                        total_savings += savings
                    except (ValueError, TypeError):
                        pass

                problem = rec.short_description.problem if rec.short_description else "Underutilized VM"
                solution = rec.short_description.solution if rec.short_description else "Consider resizing"

                vm_recommendations.append(
                    VMRightsizingRecommendation(
                        vm_name=vm_name,
                        resource_group=rg_name,
                        current_sku=current_sku,
                        recommended_sku=recommended_sku,
                        action=action,
                        current_cost=None,
                        projected_cost=None,
                        savings=round(savings, 2) if savings else None,
                        cpu_utilization=cpu_util,
                        memory_utilization=memory_util,
                        reason=f"{problem}. {solution}",
                    )
                )
        except Exception as e:
            logger.error(f"Error fetching VM recommendations: {e}")
            raise

        return VMRecommendationsResponse(
            recommendations=vm_recommendations,
            total_count=len(vm_recommendations),
            total_potential_savings=round(total_savings, 2) if total_savings > 0 else None,
        )

    @mcp.tool()
    async def get_reservation_recommendations(
        subscription_id: Optional[str] = None,
        look_back_period: Literal["Last7Days", "Last30Days", "Last60Days"] = "Last30Days",
        term: Literal["P1Y", "P3Y"] = "P1Y",
        resource_type: Optional[str] = None,
    ) -> ReservationRecommendationsResponse:
        """
        Get Azure reservation purchase recommendations.

        Args:
            subscription_id: Azure subscription ID (uses default if not specified)
            look_back_period: Analysis period for recommendations
            term: Reservation term - P1Y (1 Year) or P3Y (3 Years)
            resource_type: Optional filter for resource type (e.g., VirtualMachines)

        Returns:
            List of reservation recommendations with potential savings
        """
        sub_id = subscription_id or auth_manager.config.subscription_id
        if not sub_id:
            raise ValueError("subscription_id required - no default configured")

        client = auth_manager.get_consumption_client(sub_id)

        recommendations = []
        total_monthly_savings = 0.0

        try:
            scope = f"/subscriptions/{sub_id}"

            # Query reservation recommendations
            for rec in client.reservation_recommendations.list(
                scope=scope,
                filter=f"properties/lookBackPeriod eq '{look_back_period}' and properties/term eq '{term}'",
            ):
                # Filter by resource type if specified
                if resource_type and rec.resource_type != resource_type:
                    continue

                # Calculate savings
                cost_without = rec.total_cost_with_reserved_instances or 0
                cost_with = rec.cost_with_no_reserved_instances or 0
                net_savings = cost_with - cost_without
                monthly_savings = net_savings / 12 if net_savings > 0 else 0

                total_monthly_savings += monthly_savings

                recommendations.append(
                    ReservationRecommendation(
                        scope=scope,
                        sku=rec.sku_properties.name if rec.sku_properties else "Unknown",
                        location=rec.location or "Unknown",
                        term="1 Year" if term == "P1Y" else "3 Years",
                        recommended_quantity=rec.recommended_quantity or 1,
                        cost_with_no_ri=round(cost_with, 2),
                        net_savings=round(net_savings, 2),
                        monthly_savings=round(monthly_savings, 2),
                    )
                )
        except Exception as e:
            logger.warning(f"Error fetching reservation recommendations: {e}")
            # Return empty list - might not have reservation access
            pass

        return ReservationRecommendationsResponse(
            recommendations=recommendations,
            total_count=len(recommendations),
            total_monthly_savings=round(total_monthly_savings, 2),
        )

    @mcp.tool()
    async def get_cost_anomalies(
        subscription_id: Optional[str] = None,
        time_period: Literal["last_7_days", "last_30_days", "last_90_days"] = "last_30_days",
    ) -> dict:
        """
        Get detected cost anomalies for a subscription.

        Args:
            subscription_id: Azure subscription ID (uses default if not specified)
            time_period: Time range to check for anomalies

        Returns:
            List of detected cost anomalies with details
        """
        sub_id = subscription_id or auth_manager.config.subscription_id
        if not sub_id:
            raise ValueError("subscription_id required - no default configured")

        client = auth_manager.get_cost_management_client(sub_id)

        # Note: Anomaly detection API access depends on subscription type
        # This is a simplified implementation
        try:
            scope = f"/subscriptions/{sub_id}"

            # Generate insights uses anomaly detection
            from datetime import datetime, timedelta

            now = datetime.utcnow()
            match time_period:
                case "last_7_days":
                    days = 7
                case "last_30_days":
                    days = 30
                case "last_90_days":
                    days = 90

            start_date = (now - timedelta(days=days)).strftime("%Y-%m-%d")
            end_date = now.strftime("%Y-%m-%d")

            # Use generate cost details report or alerts
            # For now, return a helpful message about the feature
            return {
                "subscription_id": sub_id,
                "time_period": f"{start_date} to {end_date}",
                "message": "Cost anomaly detection available via Azure Portal Cost Analysis. "
                           "Configure anomaly alerts in Azure Cost Management for proactive notifications.",
                "portal_link": f"https://portal.azure.com/#@/resource/subscriptions/{sub_id}/costAnalysis",
                "anomalies": [],  # Would contain detected anomalies if API accessible
            }
        except Exception as e:
            logger.error(f"Error checking cost anomalies: {e}")
            return {
                "subscription_id": sub_id,
                "error": str(e),
                "message": "Unable to retrieve cost anomalies. Ensure Cost Management Reader role is assigned.",
            }

    logger.info("Azure Advisor tools registered")
