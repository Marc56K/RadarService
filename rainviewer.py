from __future__ import annotations
import io
import logging
from typing import Optional
import time
from dataclasses import dataclass, field
from PIL import Image, ImageDraw, ImageFont
from datetime import datetime
import pytz
from threading import RLock
from download import download_file, download_image
from openstreetmap import load_osm_tile
from tile_utils import PointOfInterest, TileCoord, create_error_image, draw_poi_marker, get_tile_coordinates, image_to_jpeg, stich_and_crop_poi

# default_font = ImageFont.load_default().font_variant(size=30) # type: ignore
default_font = ImageFont.truetype("DejaVuSans.ttf", 30)

@dataclass
class RainViewerRecord:
    poi: PointOfInterest
    time: int
    path: str
    image_jpeg: Optional[io.BytesIO] = None
    error: Optional[str] = None

    @property
    def id(self) -> tuple:
        return (self.poi, self.time, self.path)
    
    @property
    def expired(self) -> bool:
        return (time.time() - self.time) > 60 * 60 * 6 # 6 hours

    def download_and_render(self) -> bool:
        self.image_jpeg = None
        self.error = None
        try:
            imgs: dict[TileCoord, Image.Image] = dict()
            for coord in get_tile_coordinates(self.poi):
                radar_img: Image.Image = download_image(f"https://tilecache.rainviewer.com{self.path}/512/{coord.z}/{coord.x}/{coord.y}/2/0_0.png")
                map_img: Image.Image = load_osm_tile(coord)
                img = Image.alpha_composite(map_img, radar_img)
                draw_poi_marker(img, coord)
                imgs[coord] = img

            image = stich_and_crop_poi(imgs)
            local_tz = pytz.timezone('Europe/Berlin')
            dt = datetime.fromtimestamp(self.time, tz=local_tz)
            time_str = dt.strftime('%Y-%m-%d %H:%M:%S')
            drw = ImageDraw.Draw(image)
            drw.text((98, 6), time_str, fill='black', font=default_font)
            drw.text((97, 5), time_str, fill='white', font=default_font)

            self.image_jpeg = image_to_jpeg(image)
        except Exception as ex:
            logging.error(str(ex))
            self.error = str(ex)
            return False
        return self.image_jpeg is not None

@dataclass
class RainViewer:
    poi: PointOfInterest
    records: list[RainViewerRecord] = field(default_factory=list)
    error_jpeg: Optional[io.BytesIO] = None

    last_used: float = field(default_factory=time.time)
    last_update: float = 0.0

    lock: RLock = field(default_factory=RLock)

    @property
    def expired(self) -> bool:
        return (time.time() - self.last_used) > 60 * 30 # 30 minutes

    def update(self, max_records: int = 5):
        with self.lock:
            now: float = time.time()
            if self.last_update > 0.0 and (now - self.last_update) < 60 * 5: # 5 minutes
                return # still up-to-date
            self.last_update = now
            self.records = [rec for rec in self.records if not rec.expired]

            try:
                data = download_file("https://api.rainviewer.com/public/weather-maps.json").json()
                radar_dict: dict = data.get("radar", {})
                items = list(radar_dict.get("past", []))
                items += list(radar_dict.get("nowcast", []))

                old_records_by_id = {rec.id: rec for rec in self.records}
                self.records = []

                errors: set[str] = set()
                for item in reversed(items):
                    if len(self.records) == max_records:
                        break

                    new_record = RainViewerRecord(poi=self.poi, time=item["time"], path=item["path"])
                    old_record = old_records_by_id.get(new_record.id)
                    if old_record:
                        self.records.insert(0, old_record)
                    elif new_record.download_and_render():
                        self.records.insert(0, new_record)
                    elif new_record.error:
                        errors.add(new_record.error)

                if not self.records:
                    if errors:
                        raise Exception("; ".join(errors))
                    raise Exception("no radar data")
            except Exception as ex:
                logging.error(str(ex))
                self.error_jpeg = image_to_jpeg(create_error_image(str(ex)))
        
    def get_jpeg_images(self) -> list[io.BytesIO]:
        with self.lock:
            self.last_used = time.time()
            self.update()
            jpeg_images: list[io.BytesIO] = [rec.image_jpeg for rec in self.records if rec.image_jpeg]
            if not jpeg_images and self.error_jpeg:
                jpeg_images.append(self.error_jpeg)
            return jpeg_images
        
    def get_next_jpeg_image(self) -> Optional[io.BytesIO]:
        with self.lock:
            images = self.get_jpeg_images()
            if images:
                idx: int = int(time.time()) % len(images)
                buffer: io.BytesIO = images[idx]
                buffer.seek(0)
                return buffer
        return None
