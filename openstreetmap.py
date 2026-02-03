import hashlib
import logging
import os
from download import download_image
from tile_utils import TileCoord
from PIL import Image, ImageOps

def get_osm_tile_url(coords: TileCoord) -> str:
    return f"https://basemaps.cartocdn.com/rastertiles/voyager/{coords.z}/{coords.x}/{coords.y}@2x.png" # 512x512
    # return f"https://basemaps.cartocdn.com/rastertiles/voyager/{coords.z}/{coords.x}/{coords.y}@1x.png" # 256x256
    # return f"https://tile.openstreetmap.org/{coords.z}/{coords.x}/{coords.y}.png" # 256x256
    # return f"https://tile.memomaps.de/tilegen/{coords.z}/{coords.x}/{coords.y}.png" # 256x256

def load_osm_tile(coords: TileCoord) -> Image.Image:
    cache_dir = ".image_cache"
    if not os.path.exists(cache_dir):
        os.makedirs(cache_dir)
    
    url = get_osm_tile_url(coords)
    url_hash = hashlib.md5(url.encode()).hexdigest()
    cache_file = os.path.join(cache_dir, f"{url_hash}.png")
   
    if os.path.exists(cache_file):
        logging.info(f"loading {cache_file}")
        image = Image.open(cache_file)
        image.load()
        return image

    image = download_image(url)
    image = ImageOps.invert(image.convert('RGB')).convert('RGBA')
    image.save(cache_file)
    return image
    