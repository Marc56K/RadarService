import requests
import logging
from dataclasses import dataclass
from PIL import Image, ImageOps, ImageDraw, ImageFont
from datetime import datetime
import pytz
from openstreetmap import get_osm_tile_url
from tile_utils import TileCoord, download_image, draw_poi_marker, get_tile_coordinates, stich_and_crop_poi

default_font = ImageFont.load_default().font_variant(size=30) # type: ignore

@dataclass(frozen=True)
class RainViewerRecord:
    time: int
    path: str

    def get_rainviewer_tile_url(self, coords: TileCoord) -> str:
        return f"https://tilecache.rainviewer.com{self.path}/512/{coords.z}/{coords.x}/{coords.y}/2/0_0.png"
    
    def get_image(self, latitude: float, longitude: float, zoom: int) -> Image.Image:
        coords: list[TileCoord] = get_tile_coordinates(latitude, longitude, zoom)
        imgs: dict[TileCoord, Image.Image] = dict()
        for coord in coords:
            map_img: Image.Image = download_image(get_osm_tile_url(coord), use_cache=True)
            map_img = ImageOps.invert(map_img.convert('RGB')).convert('RGBA')
            radar_img: Image.Image = download_image(self.get_rainviewer_tile_url(coord), use_cache=False)

            img = Image.alpha_composite(map_img, radar_img)
            draw_poi_marker(img, coord)

            imgs[coord] = img

        poi_img: Image.Image = stich_and_crop_poi(imgs)
        local_tz = pytz.timezone('Europe/Berlin')
        dt = datetime.fromtimestamp(self.time, tz=local_tz)
        time_str = dt.strftime('%Y-%m-%d %H:%M:%S')
        ImageDraw.Draw(poi_img).text((poi_img.width / 2, 5), time_str, fill='white', anchor="ma", stroke_width=1, stroke_fill='black', font=default_font)

        return poi_img

def get_rainviewer_radar_nowcasts(max_records: int = 5) -> list[RainViewerRecord]:
    """
    Fetch radar nowcast data from RainViewer API.
    
    Returns:
        A list of RadarNowcast objects, ordered by time.
    """
    url = "https://api.rainviewer.com/public/weather-maps.json"
    logging.info(url)
    response = requests.get(url)
    response.raise_for_status()
    
    data = response.json()
    nowcasts = list(data["radar"]["past"])
    nowcasts += list(data["radar"]["nowcast"])
    
    # Convert to dataclass instances and sort by time
    result = sorted([RainViewerRecord(time=item["time"], path=item["path"]) for item in nowcasts], key=lambda x: x.time)
    if len(result) > max_records:
        return result[-max_records:]
    return result
