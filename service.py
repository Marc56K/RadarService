from dataclasses import dataclass, field
import io
import logging
import time
from threading import Lock
from typing import Any, Optional
from flask_classful import FlaskView, route
from flask import request, Response, stream_with_context
from rainviewer import get_rainviewer_radar_nowcasts
from tile_utils import create_error_image, image_to_jpeg

logger = logging.getLogger(__name__)

@dataclass
class CacheItem:
    value: Any
    max_age: float
    created: float = field(default_factory=time.time)

class Context:
    def __init__(self):
        self._lock = Lock()
        self._cache: dict[Any, CacheItem] = dict()

    def update_cache(self):
        expired: list[Any] = []
        for key, item in self._cache.items():
            age: float = time.time() - item.created
            if age > item.max_age:
                expired.append(key)
        for key in expired:
            self._cache.pop(key)

    def add_to_cache(self, key: Any, value: Any, max_age: float):
        self.update_cache()
        self._cache[key] = CacheItem(value, max_age)

    def try_get_from_cache(self, key: Any) -> Optional[Any]:
        self.update_cache()
        if item := self._cache.get(key):
            return item.value
        return None

    def fetch_images(self, lat: float, lon: float, zoom: int) -> list[io.BytesIO]:
        with self._lock:
            cache_key = (lat, lon, zoom)
            if cached_images := self.try_get_from_cache(cache_key):
                return cached_images

            images: list[io.BytesIO] = []
            try:
                for radar_record in get_rainviewer_radar_nowcasts():
                    img = radar_record.get_image(lat, lon, zoom)
                    images.append(image_to_jpeg(img))
            except Exception as ex:
                logger.error(ex)
                img = create_error_image(str(ex))
                images.append(image_to_jpeg(img))

            self.add_to_cache(cache_key, images, 300)
            return images



class Endpoints(FlaskView):
    def __init__(self, ctx: Context):
        self.ctx = ctx

    @route('/')
    def index(self):
        lat = float(request.args.get("lat", 52.26522))
        lon = float(request.args.get("lon", 10.52525))
        zoom = int(request.args.get("zoom", 9))

        def generate():
            while True:
                images: list[io.BytesIO] = self.ctx.fetch_images(lat, lon, zoom)

                if images:
                    buffer: io.BytesIO = images[int(time.time()) % len(images)]
                    buffer.seek(0)
                    yield b'--FRAME\r\nContent-Type: image/jpeg\r\n\r\n'
                    yield buffer.getvalue()
                    yield b'\r\n'

                time.sleep(1.0)

        return Response(stream_with_context(generate()), mimetype="multipart/x-mixed-replace; boundary=FRAME")