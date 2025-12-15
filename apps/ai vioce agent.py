import os
import time
import wave
import json
import math
import struct
import requests
import pyaudio
import pygame
from groq import Groq

# --- Configuration ---
GROQ_API_KEY = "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"
DEEPGRAM_API_KEY = "29d10e8cd26178723fb8dc3904b8982cc27c7b89"

# Audio Settings
CHUNK = 1024
FORMAT = pyaudio.paInt16
CHANNELS = 1
RATE = 44100
SILENCE_THRESHOLD = 1000
SILENCE_DURATION = 0.6  # Reduced for snappier turn-taking
MAX_DURATION = 60
INPUT_FILENAME = "input.wav"

# Initialize Groq
client = Groq(api_key=GROQ_API_KEY)


def get_rms(data_chunk):
    """Calculates volume level."""
    try:
        count = len(data_chunk) / 2
        format = "%dh" % count
        shorts = struct.unpack(format, data_chunk)
        sum_squares = sum(s ** 2 for s in shorts)
        return math.sqrt(sum_squares / count)
    except Exception:
        return 0


def record_audio_smart(filename):
    """Records audio until silence is detected."""
    print(f"\n🔴 Listening...")

    p = pyaudio.PyAudio()
    try:
        stream = p.open(format=FORMAT, channels=CHANNELS,
                        rate=RATE, input=True,
                        frames_per_buffer=CHUNK)
    except Exception as e:
        print(f"Error opening mic: {e}")
        return False

    frames = []
    start_time = time.time()
    last_sound_time = time.time()
    is_speaking = False

    try:
        while True:
            data = stream.read(CHUNK, exception_on_overflow=False)
            frames.append(data)

            rms = get_rms(data)
            current_time = time.time()

            # Detect Speech
            if rms > SILENCE_THRESHOLD:
                is_speaking = True
                last_sound_time = current_time

            # Detect Silence after speech
            if is_speaking and (current_time - last_sound_time > SILENCE_DURATION):
                break

            # Timeout if no speech at all (wait 3s then reset loop)
            if not is_speaking and (current_time - start_time > 3.0):
                stream.stop_stream()
                stream.close()
                p.terminate()
                return False  # Return False to indicate "silence/no input"

    except KeyboardInterrupt:
        pass

    stream.stop_stream()
    stream.close()
    p.terminate()

    # Only save if we actually heard something
    if not is_speaking:
        return False

    with wave.open(filename, 'wb') as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(p.get_sample_size(FORMAT))
        wf.setframerate(RATE)
        wf.writeframes(b''.join(frames))

    return True


def transcribe_audio(filename):
    url = "https://api.deepgram.com/v1/listen?model=nova-2&smart_format=true"
    headers = {"Authorization": f"Token {DEEPGRAM_API_KEY}", "Content-Type": "audio/wav"}

    try:
        with open(filename, "rb") as audio:
            response = requests.post(url, headers=headers, data=audio)

        response_data = response.json()
        if 'results' in response_data and 'channels' in response_data['results']:
            transcript = response_data['results']['channels'][0]['alternatives'][0]['transcript']
            return transcript
        return ""
    except Exception:
        return ""


def speak_and_play_stream(text):
    """
    Streams TTS audio directly to speakers for lowest latency.
    Uses Raw PCM (linear16) to avoid file saving overhead.
    """
    if not text: return False

    # 24000Hz is optimal for Aura voices
    url = "https://api.deepgram.com/v1/speak?model=aura-asteria-en&encoding=linear16&sample_rate=24000"
    headers = {
        "Authorization": f"Token {DEEPGRAM_API_KEY}",
        "Content-Type": "application/json"
    }

    try:
        # stream=True allows us to play audio as it arrives
        response = requests.post(url, headers=headers, json={"text": text}, stream=True)

        if response.status_code == 200:
            p = pyaudio.PyAudio()
            stream = p.open(format=pyaudio.paInt16,
                            channels=1,
                            rate=24000,
                            output=True)

            # Read chunks from network and play immediately
            for chunk in response.iter_content(chunk_size=1024):
                if chunk:
                    stream.write(chunk)

            stream.stop_stream()
            stream.close()
            p.terminate()
            return True
        else:
            print(f"   [TTS Error: {response.status_code}]")
            return False
    except Exception as e:
        print(f"   [TTS Error: {e}]")
        return False


def cleanup_files():
    if os.path.exists(INPUT_FILENAME):
        try:
            os.remove(INPUT_FILENAME)
        except:
            pass


def save_history(history):
    """Saves the conversation history to a JSON file."""
    if not history or len(history) <= 1: # Don't save if only system prompt
        return

    try:
        with open("conversation_history.json", "a") as f:
            # Create a session entry with a timestamp
            session_entry = {
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "conversation": history
            }
            f.write(json.dumps(session_entry, indent=2))
            f.write("\n") # Add a newline for separation between sessions
        print("\n📝 Conversation history saved.")
    except Exception as e:
        print(f"\n[Error saving history: {e}]")


def run_voice_assistant():
    history = [
        {"role": "system", "content": "You are a fast, witty voice assistant. Keep answers super short (1 sentence)."}
    ]

    print("\n--- ⚡ Low-Latency Voice AI (Streaming Mode) ---")
    print("Speak naturally. Say 'Stop' to exit.")
    print("Press Ctrl+C to exit.\n")

    cleanup_files()

    while True:
        try:
            # 1. Listen (Smart Record)
            if not record_audio_smart(INPUT_FILENAME):
                continue

            # 2. Transcribe
            user_text = transcribe_audio(INPUT_FILENAME)
            if not user_text.strip():
                continue

            print(f"🗣️  You: {user_text}")

            # Check for stop command
            if "stop" in user_text.lower():
                print("🛑 Stopping as requested.")
                save_history(history)
                cleanup_files()
                break

            history.append({"role": "user", "content": user_text})

            # 3. AI Response
            completion = client.chat.completions.create(
                model="llama-3.3-70b-versatile",  # Fastest model
                messages=history,
                temperature=0.5,
                max_tokens=200,
            )

            agent_response = completion.choices[0].message.content
            print(f"🤖 AI: {agent_response}")
            history.append({"role": "assistant", "content": agent_response})

            # 4. Stream Audio Response (Low Latency)
            speak_and_play_stream(agent_response)

            cleanup_files()

        except KeyboardInterrupt:
            print("\n👋 Goodbye!")
            save_history(history)
            cleanup_files()
            break
        except Exception as e:
            print(f"Error: {e}")


if __name__ == "__main__":
    run_voice_assistant()