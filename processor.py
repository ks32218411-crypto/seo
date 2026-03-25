import re
import os
import requests
import random
import zipfile
import tempfile
import nltk
from deep_translator import GoogleTranslator

def ensure_nltk_data():
    """클라우드 서버(리눅스)가 구동될 때 NLTK 모델이 메모리에 있는지 확인"""
    try:
        nltk.data.find('tokenizers/punkt')
        nltk.data.find('taggers/averaged_perceptron_tagger_eng')
    except LookupError:
        nltk.download('punkt', quiet=True)
        nltk.download('punkt_tab', quiet=True)
        nltk.download('averaged_perceptron_tagger_eng', quiet=True)
        nltk.download('averaged_perceptron_tagger', quiet=True)

ensure_nltk_data()

def clean_text(text):
    text = re.sub(r'<[^>]+>', '', text)
    text = re.sub(r'\[.*?\]|\(.*\)', '', text)
    text = re.sub(r'[^가-힣a-zA-Z0-9\s.,!?]', '', text)
    return text.strip()

def extract_keyword(kor_text, callback_log=None):
    if not kor_text:
        return "nature" # fallback
        
    try:
        translator = GoogleTranslator(source='ko', target='en')
        eng_text = translator.translate(kor_text)
        if callback_log: callback_log(f"🔎 번역 완료: {eng_text}")
        
        words = nltk.word_tokenize(eng_text)
        tags = nltk.pos_tag(words)
        
        nouns = [word for word, tag in tags if tag.startswith('NN')]
        
        if not nouns:
            return "nature"
            
        return random.choice(nouns)
    except Exception as e:
        if callback_log: callback_log(f"⚠️ 에러: {e}")
        return "nature"

def search_and_download_pexels(api_key, keyword, out_dir, index, orientation="landscape", callback_log=None):
    if callback_log: callback_log(f"🎬 '{keyword}' Pexels 파싱 시도...")
    
    headers = {"Authorization": api_key}
    url = f"https://api.pexels.com/videos/search?query={keyword}&per_page=15&orientation={orientation}"
    
    try:
        res = requests.get(url, headers=headers)
        if res.status_code != 200:
            if callback_log: callback_log(f"❌ Pexels 통신 차단 (API Error {res.status_code})")
            return False
            
        data = res.json()
        if not data.get("videos"):
            if callback_log: callback_log(f"⚠️ '{keyword}' 결과값 없음. 대체 소품 교체 중...")
            return search_and_download_pexels(api_key, "scenery", out_dir, index, orientation, callback_log)
            
        video = random.choice(data["videos"])
        video_files = video.get("video_files", [])
        
        # 가벼운 웹 재생을 위해, SD 화질(가벼운 용량)우선 혹은 HD로 타협
        sc_files = sorted(video_files, key=lambda x: x.get("width", 0), reverse=True)
        # 중간 화질의 영상을 뽑아 클라우드 메모리 확보
        best_file = sc_files[0] if len(sc_files) == 1 else sc_files[len(sc_files)//2]
        
        download_url = best_file["link"]
        if callback_log: callback_log(f"⬇️ '{keyword}' 영상 소스 픽업, 다운스트림 진행...")
        
        vid_res = requests.get(download_url, stream=True)
        filename = f"{index:03d}_{keyword}.mp4".replace(" ", "_")
        filepath = os.path.join(out_dir, filename)
        
        with open(filepath, 'wb') as f:
            for chunk in vid_res.iter_content(chunk_size=8192):
                if chunk: f.write(chunk)
                
        if callback_log: callback_log(f"✅ 클립 확보 완료: {filename}")
        return filepath
        
    except Exception as e:
        if callback_log: callback_log(f"❌ 에러: {e}")
        return False

def download_and_zip_brolls(api_key, keyword_data, orientation="landscape", log_callback=None):
    """
    keyword_data: 리스트형 딕셔너리 [{"index": 1, "keyword": "ocean", "line": "바다가 보입니다"}, ...]
    """
    job_dir = tempfile.mkdtemp(prefix="broll_cloud_")
    downloaded_files = []
    
    for item in keyword_data:
        k = item["keyword"]
        idx = item["index"]
        filepath = search_and_download_pexels(api_key, k, job_dir, idx, orientation, log_callback)
        if filepath:
            downloaded_files.append(filepath)
            
    if not downloaded_files:
        raise Exception("성공적인 영상 다운로드가 단 1건도 없었습니다.")
        
    zip_path = os.path.join(job_dir, "AI_B-Roll_PRO_Package.zip")
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for f in downloaded_files:
            zipf.write(f, os.path.basename(f))
            
    if log_callback: log_callback(f"\n🎉 패키징 압축 완료! 총 {len(downloaded_files)}개")
            
    return downloaded_files, zip_path
