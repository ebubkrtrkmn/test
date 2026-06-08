from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import requests
import re
import os

app = FastAPI()

# Allow the frontend to talk to this backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global dictionary to hold the parsed Quran data in memory
quran_db = {}

def parse_corpus():
    file_path = "quranic-corpus-morphology-0.4.txt"
    if not os.path.exists(file_path):
        print("Warning: Corpus file not found. Please put it in the backend folder.")
        return
    
    print("Loading Quranic Corpus into memory... this takes a few seconds.")
    location_regex = re.compile(r'\((\d+):(\d+):(\d+):(\d+)\)')
    
    with open(file_path, 'r', encoding='utf-8') as file:
        for line in file:
            if line.startswith('#') or not line.strip(): continue
            parts = line.strip().split('\t')
            if len(parts) < 4: continue
            
            loc_str, form, tag, features = parts[0], parts[1], parts[2], parts[3]
            match = location_regex.match(loc_str)
            
            if match:
                surah, ayah, word, token = map(int, match.groups())
                if surah not in quran_db: quran_db[surah] = {}
                if ayah not in quran_db[surah]: quran_db[surah][ayah] = []
                
                root_match = re.search(r'ROOT:([^|]+)', features)
                quran_db[surah][ayah].append({
                    "word_id": word,
                    "form": form,
                    "tag": tag, # POS tag (Noun, Verb, etc.)
                    "root": root_match.group(1) if root_match else "None"
                })
    print("Corpus loaded successfully!")

# Load data when server starts
@app.on_event("startup")
async def startup_event():
    parse_corpus()

@app.get("/api/quran/{surah}/{ayah}")
def get_ayah_data(surah: int, ayah: int):
    try:
        data = quran_db[surah][ayah]
        # Calculate Parts of Speech distribution for the chart
        pos_counts = {"Nouns": 0, "Verbs": 0, "Particles": 0, "Other": 0}
        for item in data:
            if item['tag'] == 'N' or item['tag'] == 'PN': pos_counts["Nouns"] += 1
            elif item['tag'] == 'V': pos_counts["Verbs"] += 1
            elif item['tag'] == 'P': pos_counts["Particles"] += 1
            else: pos_counts["Other"] += 1
            
        return {"words": data, "stats": pos_counts}
    except KeyError:
        raise HTTPException(status_code=404, detail="Surah or Ayah not found in database.")

@app.get("/api/hadith/{collection}/{book}/{hadith_num}")
def get_hadith(collection: str, book: int, hadith_num: int):
    # This connects to the Sunnah.com API. 
    # NOTE: You will eventually need to replace "YOUR_API_KEY" with a real key from Sunnah.com
    url = f"https://sunnah.com/api/v1/collections/{collection}/books/{book}/hadiths/{hadith_num}"
    headers = {"x-api-key": "YOUR_API_KEY"} 
    
    # For testing purposes, if you don't have a key yet, we return mock data so your app works
    return {
        "collection": collection,
        "hadithNumber": hadith_num,
        "englishText": "Narrated 'Umar bin Al-Khattab: I heard Allah's Messenger saying, 'The reward of deeds depends upon the intentions...'",
        "arabicText": "حَدَّثَنَا عَبْدُ اللَّهِ بْنُ يُوسُفَ، قَالَ أَخْبَرَنَا مَالِكٌ... إِنَّمَا الأَعْمَالُ بِالنِّيَّاتِ",
        "grade": "Sahih (Authentic) - Mock Data for Testing"
    }