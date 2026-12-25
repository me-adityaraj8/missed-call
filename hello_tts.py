import os

from sarvamai import SarvamAI
from sarvamai.play import save

client = SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"], timeout=90)

response = client.text_to_speech.convert(
    text="<happy>You came back! [LAUGH] I knew you would.",
    language_code="en-IN",
    model=os.environ["SARVAM_TTS_MODEL"],
    speaker="aparna_en_companion",
)

save(response, "output.wav")
print("Saved output.wav | request:", response.request_id, "| warnings:", getattr(response, "warnings", None))
