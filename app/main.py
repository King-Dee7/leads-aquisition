"""
Reach Out — FastAPI backend
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from pydantic import BaseModel
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.database import db
from app.services.csv_parser import parse_csv
from app.services.drip_worker import scheduler
from app.services.metrics_worker import poll_scheduler
from app.services.gmail import get_auth_url, handle_callback, is_authenticated
from app.services.pipeline import process_campaign

load_dotenv()

app = FastAPI(title="Onyx Client Acquisition")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def startup_event():
    scheduler.start()
    poll_scheduler.start()

@app.on_event("shutdown")
def shutdown_event():
    scheduler.shutdown()
    poll_scheduler.shutdown()

CONTEXT_FILE = Path("agency_context.json")

DEFAULT_CONTEXT = {
    "sender_first_name": "",
    "agency_name": "",
    "value_prop": "automate the admin and repetitive side of things to save time, cut costs and uncover hidden profit",
    "portfolio_link": "",
    "llm_provider": "gemini",
    "daily_send_limit": 30,
}


def load_context() -> dict:
    if CONTEXT_FILE.exists():
        return json.loads(CONTEXT_FILE.read_text())
    return DEFAULT_CONTEXT.copy()


def save_context(data: dict):
    CONTEXT_FILE.write_text(json.dumps(data, indent=2))


# ── Static files ─────────────────────────────────────────────────────────────

app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.get("/", response_class=HTMLResponse)
def index():
    return FileResponse("app/static/index.html")


# ── Gmail OAuth ───────────────────────────────────────────────────────────────

@app.get("/auth/gmail")
def gmail_auth():
    """Redirect user to Google OAuth consent screen."""
    url = get_auth_url()
    return RedirectResponse(url)


@app.get("/auth/gmail/callback")
def gmail_callback(code: str):
    """Handle OAuth callback, save token, redirect to app."""
    handle_callback(code)
    return RedirectResponse("/?gmail=connected")


@app.get("/api/auth/status")
def auth_status():
    return {"gmail_connected": is_authenticated()}


# ── Settings (agency context) ─────────────────────────────────────────────────

@app.get("/api/settings")
def get_settings():
    return load_context()


class SettingsPayload(BaseModel):
    sender_first_name: str
    agency_name: Optional[str] = ""
    value_prop: str
    portfolio_link: Optional[str] = ""
    llm_provider: Optional[str] = "gemini"
    daily_send_limit: int = 30


@app.post("/api/settings")
def update_settings(payload: SettingsPayload):
    save_context(payload.model_dump())
    return {"ok": True}


# ── Campaigns ─────────────────────────────────────────────────────────────────

@app.get("/api/campaigns")
def list_campaigns():
    result = db.table("campaigns").select("*").order("created_at", desc=True).execute()
    return result.data or []


@app.get("/api/campaigns/{campaign_id}")
def get_campaign(campaign_id: str):
    result = db.table("campaigns").select("*").eq("id", campaign_id).execute()
    rows = result.data or []
    if not rows:
        raise HTTPException(404, "Campaign not found")
    return rows[0]


@app.get("/api/campaigns/{campaign_id}/status")
def campaign_status(campaign_id: str):
    """Poll endpoint — returns progress counts for the campaign."""
    camp = db.table("campaigns").select("*").eq("id", campaign_id).execute().data or []
    if not camp:
        raise HTTPException(404, "Campaign not found")

    leads = db.table("leads").select("status").eq("campaign_id", campaign_id).execute().data or []
    counts = {"pending": 0, "verifying": 0, "researching": 0, "composing": 0, "ready": 0, "queued": 0, "failed": 0, "sent": 0, "done": 0}
    for lead in leads:
        s = lead.get("status", "pending")
        counts[s] = counts.get(s, 0) + 1

    return {**camp[0], "counts": counts}

@app.get("/api/metrics/{campaign_id}")
def campaign_metrics(campaign_id: str):
    leads = db.table("leads").select("*").eq("campaign_id", campaign_id).execute().data or []
    
    total_sent = 0
    replies = 0
    bounces = 0
    
    for lead in leads:
        if lead.get("status") in ["sent", "done"]:
            total_sent += 1
            
        rs = lead.get("reply_status")
        if rs in ["positive", "negative"]:
            replies += 1
        elif rs == "bounced":
            bounces += 1
            
    reply_rate = (replies / total_sent * 100) if total_sent > 0 else 0
    bounce_rate = (bounces / total_sent * 100) if total_sent > 0 else 0
    
    return {
        "total_sent": total_sent,
        "replies": replies,
        "bounces": bounces,
        "reply_rate": round(reply_rate, 1),
        "bounce_rate": round(bounce_rate, 1)
    }


@app.post("/api/campaigns")
async def create_campaign(
    background_tasks: BackgroundTasks,
    name: str = Form(...),
    file: UploadFile = File(...),
):
    context = load_context()
    required = ["sender_first_name", "value_prop"]
    missing = [k for k in required if not context.get(k)]
    if missing:
        raise HTTPException(400, f"Complete your agency settings first. Missing: {', '.join(missing)}")

    content = await file.read()
    leads = parse_csv(content)
    if not leads:
        raise HTTPException(400, "No leads with email addresses found in CSV.")

    # Create campaign row
    camp_result = db.table("campaigns").insert({
        "name": name,
        "total_leads": len(leads),
        "processed_leads": 0,
        "status": "processing",
    }).execute()
    campaign_id = camp_result.data[0]["id"]

    # Insert all leads
    rows = [{"campaign_id": campaign_id, "status": "pending", **lead} for lead in leads]
    db.table("leads").insert(rows).execute()

    # Start background pipeline
    background_tasks.add_task(process_campaign, campaign_id, context)

    return {"id": campaign_id, "total_leads": len(leads)}


@app.delete("/api/campaigns/{campaign_id}")
def delete_campaign(campaign_id: str):
    # Supabase handles cascading deletes if configured, but to be sure, let's delete leads first
    db.table("leads").delete().eq("campaign_id", campaign_id).execute()
    db.table("campaigns").delete().eq("id", campaign_id).execute()
    return {"ok": True}


# ── Leads ─────────────────────────────────────────────────────────────────────

@app.get("/api/campaigns/{campaign_id}/leads")
def list_leads(campaign_id: str):
    result = db.table("leads").select("*").eq("campaign_id", campaign_id).order("created_at").execute()
    return result.data or []


class LeadUpdate(BaseModel):
    subject_line: Optional[str] = None
    email_draft: Optional[str] = None


@app.patch("/api/leads/{lead_id}")
def update_lead(lead_id: str, payload: LeadUpdate):
    """Allow editing the subject or draft before sending."""
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(400, "Nothing to update")
    db.table("leads").update(updates).eq("id", lead_id).execute()
    return {"ok": True}


@app.post("/api/leads/{lead_id}/send")
def queue_lead_email(lead_id: str):
    if not is_authenticated():
        raise HTTPException(403, "Gmail not connected. Go to /auth/gmail first.")

    result = db.table("leads").select("*").eq("id", lead_id).execute()
    rows = result.data or []
    if not rows:
        raise HTTPException(404, "Lead not found")

    lead = rows[0]
    if lead["status"] in ["sent", "queued"]:
        raise HTTPException(400, f"Already {lead['status']}")
    if lead["status"] != "ready":
        raise HTTPException(400, f"Lead is not ready yet (status: {lead['status']})")
    if not lead.get("email_draft"):
        raise HTTPException(400, "No email draft found")

    db.table("leads").update({
        "status": "queued",
        "queued_at": datetime.now(timezone.utc).isoformat(),
    }).eq("id", lead_id).execute()

    return {"ok": True}


@app.post("/api/campaigns/{campaign_id}/send-all")
def queue_all(campaign_id: str):
    """Queue all ready leads in a campaign for the drip sender."""
    if not is_authenticated():
        raise HTTPException(403, "Gmail not connected. Go to /auth/gmail first.")

    leads = db.table("leads").select("*").eq("campaign_id", campaign_id).eq("status", "ready").execute().data or []
    queued = 0
    errors = []

    for lead in leads:
        try:
            db.table("leads").update({
                "status": "queued",
                "queued_at": datetime.now(timezone.utc).isoformat(),
            }).eq("id", lead["id"]).execute()
            queued += 1
        except Exception as e:
            errors.append({"lead_id": lead["id"], "error": str(e)})

    return {"sent": queued, "errors": errors}
