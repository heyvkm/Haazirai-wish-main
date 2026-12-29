from resemblyzer import VoiceEncoder, preprocess_wav
import librosa
import streamlit as st
import numpy as np
import io

@st.cache_resource
def load_voice_encoding():
    return VoiceEncoder()

def check_voice_quality(audio, sr):
    """
    Return None if the recording is clear enough to enroll, else the reason.
    """
    if len(audio) < sr:
        return "Recording is too short. Please speak for 3-4 seconds."

    if np.mean(np.abs(audio) >= 0.99) > 0.01:
        return "Voice is distorted (too loud). Keep the mic a little away and record again."

    # loudness of each small frame: quiet frames show the noise, loud frames the voice
    frames = librosa.feature.rms(y=audio, frame_length=1024, hop_length=512)[0]
    noise, voice = np.percentile(frames, [10, 90])

    if voice < 0.01:
        return "Voice is too low. Speak louder, closer to the mic."

    if voice < noise * 3:
        return "Too much background noise. Record again in a quiet place."

    speech_samples = sum(end - start for start, end in librosa.effects.split(audio, top_db=30))
    if speech_samples < sr * 1.5:
        return "Not enough speech. Please say a full sentence."

    return None


def get_voice_embedding(audio_bytes):
    """
    Return (embedding, None) for a clear recording, else (None, reason).
    """
    try:
        audio, sr = librosa.load(io.BytesIO(audio_bytes), sr=16000)

        problem = check_voice_quality(audio, sr)
        if problem:
            return None, problem

        encoder = load_voice_encoding()
        wav = preprocess_wav(audio)
        embedding = encoder.embed_utterance(wav)
        return embedding.tolist(), None  # 256 Dim. vector list
    except Exception as e:
        return None, f"Voice recog error: {e}"

def identify_speaker(new_embedding, candidate_dict, threshold=0.65):
    if new_embedding is None or not candidate_dict:
        return None, 0.0
    
    best_sid = None
    best_score = -1.0
    
    for sid, stored_embedding in candidate_dict.items():
        if stored_embedding:
            # Cosine similarity
            similarity = np.dot(new_embedding, stored_embedding)
            if similarity > best_score:
                best_score = similarity
                best_sid = sid
                
    if best_score >= threshold:
        return best_sid, float(best_score)
    return None, float(best_score)

def process_bulk_audio(audio_bytes, candidates_dict, threshold=0.65):
    try:
        encoder = load_voice_encoding()        
        audio, sr = librosa.load(io.BytesIO(audio_bytes), sr=16000)
        segments = librosa.effects.split(audio, top_db=30)
        
        identified_results = {}
        
        for start, end in segments:
            if (end - start) < sr * 0.5:
                continue
            
            segment_audio = audio[start:end]
            wav = preprocess_wav(segment_audio)
            embedding = encoder.embed_utterance(wav)
            
            sid, score = identify_speaker(embedding, candidates_dict, threshold)
            
            if sid:
                if sid not in identified_results or score > identified_results[sid]:
                    identified_results[sid] = score
                    
        return identified_results
                
    except Exception as e:
        st.error(f"Bulk process error: {e}")
        return {}
