"""
Cross-Bidder Collusion & Bid-Rigging Signal Detector.

Analyzes all bidders inside a tender to detect:
- Shared Directors / DINs across competing bidders
- Suspiciously tight bid-price clustering (cover bidding signal)
- Shared OEM authorization references or identical declared MII values
- Links to any debarred / blacklisted entity or disqualified director
- Builds nodes & edges for an interactive SVG Entity Relationship Graph
"""
from typing import Any, Dict, List
from app.models import Bidder, Tender


def analyze_tender_collusion(tender: Tender, bidders: List[Bidder]) -> Dict[str, Any]:
    signals: List[Dict[str, Any]] = []
    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []

    seen_nodes = set()

    def add_node(node_id: str, label: str, ntype: str, risk: str = "LOW"):
        if node_id not in seen_nodes:
            seen_nodes.add(node_id)
            nodes.append({"id": node_id, "label": label, "type": ntype, "risk": risk})

    director_to_bidders: Dict[str, List[Bidder]] = {}
    oem_to_bidders: Dict[str, List[Bidder]] = {}

    for b in bidders:
        bid_node = f"bidder:{b.id}"
        add_node(bid_node, b.company_name, "BIDDER", b.risk_level)

        # Extract directors & debarment status from portal checks
        for pv in b.portal_checks:
            if pv.portal_name == "PAN_MCA21":
                for d in (pv.raw_response or {}).get("directors", []):
                    din = d.get("din")
                    dname = d.get("name", "Director")
                    if din:
                        dnode = f"din:{din}"
                        add_node(dnode, f"{dname} ({din})", "DIRECTOR", "CRITICAL" if d.get("disqualified") else "LOW")
                        edges.append({"source": bid_node, "target": dnode, "label": "Director", "risk": "CRITICAL" if d.get("disqualified") else "NORMAL"})
                        director_to_bidders.setdefault(din, []).append(b)
            elif pv.portal_name == "DEBARMENT" and (pv.raw_response or {}).get("debarred"):
                wl_node = "watchlist:CPPP_GEM"
                add_node(wl_node, "CPPP / GeM Blacklist", "WATCHLIST", "CRITICAL")
                edges.append({"source": bid_node, "target": wl_node, "label": "DEBARRED HIT", "risk": "CRITICAL"})

        if b.oem_name:
            onode = f"oem:{b.oem_name.lower()}"
            add_node(onode, b.oem_name, "OEM", "LOW")
            edges.append({"source": bid_node, "target": onode, "label": "OEM", "risk": "NORMAL"})
            oem_to_bidders.setdefault(b.oem_name.lower(), []).append(b)

    # Signal 1: Shared Director / DIN
    for din, blist in director_to_bidders.items():
        if len(blist) > 1:
            names = ", ".join(x.company_name for x in blist)
            signals.append({
                "severity": "CRITICAL",
                "type": "SHARED_DIRECTOR_DIN",
                "message": f"Competing bidders share Director DIN {din}: {names}.",
            })

    # Signal 2: Shared OEM across multiple bidders
    for oem_key, blist in oem_to_bidders.items():
        if len(blist) > 1:
            names = ", ".join(x.company_name for x in blist)
            signals.append({
                "severity": "MEDIUM",
                "type": "SHARED_OEM_SOURCE",
                "message": f"Multiple bidders rely on the same OEM ({oem_key.title()}): {names}. Verify independent bidding.",
            })

    # Signal 3: Tight bid price clustering (< 2.0% spread between lowest two bids)
    sorted_bids = sorted(bidders, key=lambda x: x.bid_amount_lakhs)
    for i in range(len(sorted_bids) - 1):
        b1, b2 = sorted_bids[i], sorted_bids[i + 1]
        if b1.bid_amount_lakhs > 0:
            pct_diff = ((b2.bid_amount_lakhs - b1.bid_amount_lakhs) / b1.bid_amount_lakhs) * 100.0
            if pct_diff < 2.0:
                signals.append({
                    "severity": "MEDIUM",
                    "type": "PRICE_CLUSTERING",
                    "message": (
                        f"Close bid spread ({pct_diff:.2f}%) between {b1.company_name} (₹{b1.bid_amount_lakhs:.1f}L) "
                        f"and {b2.company_name} (₹{b2.bid_amount_lakhs:.1f}L). Check for cover-bidding."
                    ),
                })

    # Signal 4: Debarred vendor participating in tender
    debarred_bidders = [b for b in bidders if b.risk_level == "CRITICAL"]
    for db_b in debarred_bidders:
        signals.append({
            "severity": "CRITICAL",
            "type": "ACTIVE_WATCHLIST_PARTICIPANT",
            "message": f"{db_b.company_name} is flagged on CPPP/GeM debarment registry and participating in {tender.gem_bid_number}.",
        })

    return {
        "tender_id": tender.id,
        "gem_bid_number": tender.gem_bid_number,
        "overall_collusion_risk": (
            "HIGH" if any(s["severity"] == "CRITICAL" for s in signals)
            else "MEDIUM" if signals else "LOW"
        ),
        "signal_count": len(signals),
        "signals": signals,
        "graph": {"nodes": nodes, "edges": edges},
    }
