"""API d'onboarding : extraction des informations d'une fiche d'entreprise par OCR.

Lancement :  uvicorn app.main:app --reload
Documentation interactive : http://127.0.0.1:8000/docs
"""
from fastapi import FastAPI

from app.api import ocr_router

app = FastAPI(
    title="Onboarding OCR - Fiches d'entreprise",
    description="Extrait le nom de l'entreprise, le matricule fiscal et l'adresse "
                "d'une fiche d'entreprise (français ou arabe).",
    version="1.0.0",
)

app.include_router(ocr_router, prefix="/ocr", tags=["OCR"])


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
