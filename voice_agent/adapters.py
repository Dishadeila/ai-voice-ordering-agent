"""Optional AWS voice adapters: Transcribe (STT), Polly (TTS), Lex (NLU).

Interfaces are small and explicit so the dialogue core stays testable
offline; implementations use boto3 lazily. In production, telephony audio
streams in, Transcribe produces the transcript, VoiceOrderingAgent.handle()
drives the dialogue, and Polly speaks the reply. Amazon Lex can front the
same intents (OrderProduct, ConfirmOrder) when managed NLU is preferred.
"""
from __future__ import annotations

from typing import Protocol


class SpeechToText(Protocol):
    def transcribe(self, audio_bytes: bytes) -> str: ...


class TextToSpeech(Protocol):
    def synthesize(self, text: str) -> bytes: ...


class PollyTTS:
    """Amazon Polly text-to-speech adapter."""

    def __init__(self, voice_id: str = "Kajal", region: str = "ap-south-1"):
        import boto3  # optional dependency
        self._client = boto3.client("polly", region_name=region)
        self.voice_id = voice_id

    def synthesize(self, text: str) -> bytes:
        resp = self._client.synthesize_speech(
            Text=text, VoiceId=self.voice_id, OutputFormat="mp3",
            Engine="neural")
        return resp["AudioStream"].read()


class TranscribeSTT:
    """Amazon Transcribe adapter (batch job over an S3-hosted recording).

    Streaming transcription uses the Transcribe Streaming API with the same
    transcript -> agent.handle() hand-off.
    """

    def __init__(self, region: str = "ap-south-1"):
        import boto3  # optional dependency
        self._client = boto3.client("transcribe", region_name=region)

    def start_job(self, job_name: str, media_uri: str,
                  language: str = "en-IN") -> str:
        self._client.start_transcription_job(
            TranscriptionJobName=job_name, LanguageCode=language,
            Media={"MediaFileUri": media_uri})
        return job_name


class LexIntentRouter:
    """Map Amazon Lex V2 intents onto the dialogue core."""

    INTENT_MAP = {"OrderProduct": "order", "ConfirmOrder": "confirm",
                  "CancelOrder": "cancel", "Checkout": "checkout"}

    def route(self, lex_event: dict) -> str:
        intent = (lex_event.get("sessionState", {})
                  .get("intent", {}).get("name", ""))
        return self.INTENT_MAP.get(intent, "unknown")
