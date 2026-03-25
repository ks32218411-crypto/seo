import re
import os
import requests
import random
import zipfile
import tempfile
import nltk
from deep_translator import GoogleTranslator

def ensure_nltk_data():
    """클라우드 서버(리눅스)가 구동될 때 NLTK 모델이 메모리에 있는지 확인 후 없으면 다운로드"""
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
        
        # 명사 추출
        nouns = [word for word, tag in tags if tag.startswith('NN')]
        
        if not nouns:
            if callback_log: callback_log("명사를 찾지 못해 기본 키워드 사용")
            return "nature"
            
        return random.choice(nouns)
        
    except Exception as e:
        if callback_log: callback_log(f"⚠️ 키워드 추출 실패: {e}")
        return "nature"

def search_and_download_pexels(api_key, keyword, out_dir, index, orientation="landscape", callback_log=None):
    if callback_log: callback_log(f"🎬 Pexels 검색 중: '{keyword}'")
    
    headers = {"Authorization": api_key}
    url = f"https://api.pexels.com/videos/search?query={keyword}&per_page=15&orientation={orientation}"
    
    try:
        res = requests.get(url, headers=headers)
        if res.status_code != 200:
            if callback_log: callback_log(f"❌ Pexels API 에러 (코드: {res.status_code})")
            return False
            
        data = res.json()
        if not data.get("videos"):
            if callback_log: callback_log(f"⚠️ '{keyword}' 검색 결과 없음. 기본 영상 피드백 루프 진입...")
            return search_and_download_pexels(api_key, "nature", out_dir, index, orientation, callback_log)
            
        # 다양한 영상을 위해 여러 결과 중 랜덤 픽업
        video = random.choice(data["videos"])
        video_files = video.get("video_files", [])
        
        # HD 화질 필터링 추출
        hd_files = [f for f in video_files if f.get("quality") == "hd"]
        best_file = hd_files[0] if hd_files else video_files[0]
        
        download_url = best_file["link"]
        if callback_log: callback_log(f"⬇️ 영상 픽업 완료, 클라우드 메모리로 다운로드 중...")
        
        vid_res = requests.get(download_url, stream=True)
        filename = f"{index:03d}_{keyword}.mp4".replace(" ", "_")
        filepath = os.path.join(out_dir, filename)
        
        with open(filepath, 'wb') as f:
            for chunk in vid_res.iter_content(chunk_size=8192):
                if chunk: f.write(chunk)
                
        if callback_log: callback_log(f"✅ 클라우드 저장 임시 완료: {filename}")
        return filepath
        
    except Exception as e:
        if callback_log: callback_log(f"❌ 통신 에러가 발생했습니다: {e}")
        return False

def process_broll_job(api_key, text_lines, orientation="landscape", log_callback=None):
    # C드라이브/Desktop 경로를 하드코딩하지 않고, OS 레벨의 완전 임시(Temp) 폴더에 안전하게 메모할당
    job_dir = tempfile.mkdtemp(prefix="broll_studio_")
    
    downloaded_files = []
    
    for i, line in enumerate(text_lines):
        line = line.strip()
        if not line: continue
        
        cleaned = clean_text(line)
        if not cleaned: continue
        
        if log_callback: log_callback(f"\n--- [{i+1}번 라인] 분석 중 ---")
        keyword = extract_keyword(cleaned, log_callback)
        if log_callback: log_callback(f"🔑 AI 선정 키워드: {keyword}")
        
        filepath = search_and_download_pexels(api_key, keyword, job_dir, i+1, orientation, log_callback)
        if filepath:
            downloaded_files.append(filepath)
            
    if not downloaded_files:
        raise Exception("성공적인 영상 다운로드가 단 1건도 없었습니다.")
        
    # Streamlit 클라이언트가 1개의 다운로드 버튼으로 클릭 가능하게 메모리 상에서 ZIP으로 말기
    zip_path = os.path.join(job_dir, "AI_B-Roll_Package.zip")
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for f in downloaded_files:
            zipf.write(f, os.path.basename(f))
            
    if log_callback: log_callback(f"\n🎉 패키징 완료! 총 {len(downloaded_files)}개의 영상을 압축했습니다.")
            
    return zip_path
