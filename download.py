from io import BytesIO
from PIL import Image 
import logging
import requests

def download_file(url: str) -> requests.Response:
    logging.info(f"downloading {url}")
    response = requests.get(url, headers={"User-Agent": "RadarService/0.1 (+https://example.org; contact@yourdomain.com)"})
    try:
        response.raise_for_status()
    except Exception as ex:
        content_error: str = ""
        try:
            content_error = response.content.decode("utf-8")
        except:
            pass
        if content_error:
            raise Exception(f"{ex} - {content_error}")
        raise ex
    return response

def download_image(url: str) -> Image.Image:
    resonse = download_file(url)
    return Image.open(BytesIO(resonse.content))