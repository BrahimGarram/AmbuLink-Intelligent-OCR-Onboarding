"""Routes OCR : extraction des champs d'une fiche d'entreprise."""
from typing import Literal

from fastapi import APIRouter, File, HTTPException, Query, UploadFile

from app.pipeline import process_image

ALLOWED_TYPES = {"image/png", "image/jpeg", "image/jpg", "image/tiff", "image/bmp", "image/webp"}

ocr_router = APIRouter()


@ocr_router.post("/extract")
async def extract(
    file: UploadFile = File(..., description="Image de la fiche d'entreprise"),
    langue: Literal["auto", "fr", "ar"] = Query("auto", description="Langue de la fiche"),
    texte_ocr: bool = Query(False, description="Inclure le texte OCR brut dans la réponse"),
) -> dict:
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=415, detail=f"Type de fichier non supporté : {file.content_type}")
    data = await file.read()
    try:
        return process_image(data, file.filename or "image", langue=langue, include_text=texte_ocr)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
