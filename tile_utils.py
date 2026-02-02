import io
import logging
import math
from dataclasses import dataclass
import textwrap
from PIL import Image
from io import BytesIO
import requests
import os
import hashlib
from PIL import ImageDraw, ImageFont


default_font = ImageFont.load_default().font_variant(size=24) # type: ignore

@dataclass(frozen=True)
class TileCoord:
    x: int
    y: int
    z: int
    u: float
    v: float

def get_tile_coordinates(latitude: float, longitude: float, zoom: int) -> list[TileCoord]:
    """
    Convert latitude, longitude, and zoom level to OpenStreetMap tile coordinates.
    
    Args:
        latitude: Latitude in degrees (-90 to 90)
        longitude: Longitude in degrees (-180 to 180)
        zoom: Zoom level (0 to 28)
    
    Returns:
        TileCoordinates dataclass with x, y, z tile coordinates and u, v position within tile
    """
    lat_rad: float = math.radians(latitude)
    n: float = 2.0 ** zoom
    x_float: float = (longitude + 180.0) / 360.0 * n
    y_float: float = (1.0 - math.log(math.tan(lat_rad) + (1.0 / math.cos(lat_rad))) / math.pi) / 2.0 * n
    
    x: int = int(x_float)
    y: int = int(y_float)
    u: float = x_float - x
    v: float = y_float - y
    
    tiles = [TileCoord(x=x, y=y, z=zoom, u=u, v=v)]

    if zoom == 0:
        return tiles
    
    if u > 0.5:
        tiles.append(TileCoord(x=x+1, y=y, z=zoom, u=u-1, v=v))
    else:
        tiles.append(TileCoord(x=x-1, y=y, z=zoom, u=u+1, v=v))
    
    if v > 0.5:
        tiles.append(TileCoord(x=x, y=y+1, z=zoom, u=u, v=v-1))
    else:
        tiles.append(TileCoord(x=x, y=y-1, z=zoom, u=u, v=v+1))
    
    if u > 0.5 and v > 0.5:
        tiles.append(TileCoord(x=x+1, y=y+1, z=zoom, u=u-1, v=v-1))
    elif u > 0.5 and v <= 0.5:
        tiles.append(TileCoord(x=x+1, y=y-1, z=zoom, u=u-1, v=v+1))
    elif u <= 0.5 and v > 0.5:
        tiles.append(TileCoord(x=x-1, y=y+1, z=zoom, u=u+1, v=v-1))
    else:
        tiles.append(TileCoord(x=x-1, y=y-1, z=zoom, u=u+1, v=v+1))
    
    return sorted(tiles, key=lambda t: (t.x, t.y))

def draw_poi_marker(img: Image.Image, coord: TileCoord):
    draw = ImageDraw.Draw(img)
    u, v = coord.u * img.width, coord.v * img.height
    radius = 2
    draw.ellipse([u - radius, v - radius, 
                u + radius, v + radius], outline='red', fill='red', width=2)
    
def stich_and_crop_poi(imgs: dict[TileCoord, Image.Image]) -> Image.Image:
    """
    Stitch multiple tile images into a single composite image, centered on u,v coordinates.
    
    Args:
        imgs: Dictionary mapping TileCoord to PIL Image objects
    
    Returns:
        Single stitched PIL Image object with u,v centered and cropped to tile size
    """
    if not imgs:
        raise ValueError("No images provided")
    
    if len(imgs) == 1:
        return next(iter(imgs.values()))
    
    tile_size = next(iter(imgs.values())).size[0]
    
    min_x = min(coord.x for coord in imgs.keys())
    max_x = max(coord.x for coord in imgs.keys())
    min_y = min(coord.y for coord in imgs.keys())
    max_y = max(coord.y for coord in imgs.keys())
    
    width = (max_x - min_x + 1) * tile_size
    height = (max_y - min_y + 1) * tile_size
    
    composite = Image.new("RGBA", (width, height))
    
    for coord, img in imgs.items():
        x_offset = (coord.x - min_x) * tile_size
        y_offset = (coord.y - min_y) * tile_size
        composite.paste(img, (x_offset, y_offset))
    
    # Get the main tile (u, v close to center)
    main_tile = next(coord for coord in imgs.keys() if coord.u >= 0.0 and coord.u <= 1.0 and coord.v >= 0.0 and coord.v <= 1.0)
    
    # Calculate crop to center on u,v
    center_x = (main_tile.x - min_x) * tile_size + main_tile.u * tile_size
    center_y = (main_tile.y - min_y) * tile_size + main_tile.v * tile_size
    
    crop_left = int(center_x - tile_size // 2)
    crop_top = int(center_y - tile_size // 2)
    
    return composite.crop((crop_left, crop_top, crop_left + tile_size, crop_top + tile_size))

def download_image(url: str, use_cache: bool) -> Image.Image:
    """
    Download an image from a URL and return as a Pillow Image object.
    
    Args:
        url: URL to the PNG image
    
    Returns:
        PIL Image object
    """

    def download() -> Image.Image:
        logging.info(f"loading {url}")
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
        return Image.open(BytesIO(response.content))

    if use_cache:
        cache_dir = ".image_cache"
        if not os.path.exists(cache_dir):
            os.makedirs(cache_dir)
        
        url_hash = hashlib.md5(url.encode()).hexdigest()
        cache_file = os.path.join(cache_dir, f"{url_hash}.png")
        
        if os.path.exists(cache_file):
            logging.info(f"loading {cache_file}")
            image = Image.open(cache_file)
            image.load()
            return image
        else:
            image = download()
            image.save(cache_file)
            return image
    
    return download()

def image_to_jpeg(img: Image.Image, quality=90) -> io.BytesIO:
    img_io = io.BytesIO()
    img.convert('RGB').save(img_io, 'JPEG', quality=quality)
    return img_io

def create_error_image(error: str) -> Image.Image:
    img = Image.new('RGB', (512, 512), color='black')
    offset: int = 10
    for line in textwrap.wrap(error, width=40):
        ImageDraw.Draw(img).text((10, offset), line, fill='white', font=default_font)
        offset += 24
    return img