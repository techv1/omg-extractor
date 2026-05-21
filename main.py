import cloudscraper
import re
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse

app = FastAPI(title="Omg.xxx Link Extractor")

def get_links(url: str):
    """
    Core extraction logic using cloudscraper.
    """
    scraper = cloudscraper.create_scraper(
        browser={
            'browser': 'chrome',
            'platform': 'windows',
            'desktop': True
        }
    )
    
    try:
        # 1. Solve Cloudflare & Fetch Page
        response = scraper.get(url, timeout=10)
        if response.status_code != 200:
            return {"error": f"Cloudflare check failed (Status {response.status_code})"}

        # 2. Extract Gateway URLs from Source Tags
        sources = re.findall(r"<source src='([^']+)' type='video/mp4' label=\"([^\"]+)\"", response.text)
        
        # 3. Fallback to flashvars if source tags missing
        if not sources:
            flashvars_match = re.search(r'flashvars\s*=\s*({.*?});', response.text, re.DOTALL)
            if flashvars_match:
                js_obj = flashvars_match.group(1)
                video_url = re.search(r"video_url:\s*['\"]([^\"']+)['\"]", js_obj).group(1)
                label = re.search(r"video_url_text:\s*['\"]([^\"']+)['\"]", js_obj).group(1)
                sources = [(video_url, label)]

        if not sources:
            return {"error": "No video sources found on page"}

        results = []
        for gateway_url, label in sources:
            # 4. Resolve CDN Redirect (IP-LOCKED TO THE SERVER)
            # Use allow_redirects=False to catch the Location header
            res = scraper.get(gateway_url, headers={"Referer": url}, allow_redirects=False)
            cdn_url = res.headers.get('Location', "Direct redirect failed")
            
            results.append({
                "quality": label,
                "gateway": gateway_url,
                "cdn": cdn_url
            })

        return {"url": url, "links": results}

    except Exception as e:
        return {"error": str(e)}

@app.get("/")
async def root():
    return {"status": "online", "message": "Use /extract?url=[omg_video_url]"}

@app.get("/extract")
async def extract_endpoint(url: str = Query(..., description="The Omg.xxx video page URL")):
    if "omg.xxx" not in url:
        raise HTTPException(status_code=400, detail="Invalid URL. Must be an Omg.xxx link.")
    
    data = get_links(url)
    if "error" in data:
        raise HTTPException(status_code=403, detail=data["error"])
        
    return data

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=10000)
