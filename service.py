import io
import time
from threading import RLock
from typing import Optional
from flask_classful import FlaskView, route
from flask import request, Response, send_file, stream_with_context
from rainviewer import RainViewer
from tile_utils import PointOfInterest

class Context:
    def __init__(self):
        self._lock = RLock()
        self._viewers_by_poi: dict[PointOfInterest, RainViewer] = dict()

    @property
    def lock(self) -> RLock:
        return self._lock

    def get_viewer(self, poi: PointOfInterest) -> RainViewer:
        with self.lock:
            # cleanup old viewer instances
            self._viewers_by_poi = {rv.poi: rv for rv in self._viewers_by_poi.values() if rv.poi == poi or not rv.expired}

            if poi not in self._viewers_by_poi:
                # create new viewer instance
                self._viewers_by_poi[poi] = RainViewer(poi)

            return self._viewers_by_poi[poi]



class Endpoints(FlaskView):
    def __init__(self, ctx: Context):
        self.ctx = ctx

    @route('/')
    def index(self):
        lat = float(request.args.get("lat", 52.26522))
        lon = float(request.args.get("lon", 10.52525))
        zoom = int(request.args.get("zoom", 7))

        def generate():
            while True:
                rv: RainViewer = self.ctx.get_viewer(PointOfInterest(lat, lon, zoom))
                buffer: Optional[io.BytesIO] = rv.get_next_jpeg_image()
                if buffer is not None:
                    yield b'--FRAME\r\nContent-Type: image/jpeg\r\n\r\n'
                    yield buffer.getvalue()
                    yield b'\r\n'

                time.sleep(1.0)

        return Response(stream_with_context(generate()), mimetype="multipart/x-mixed-replace; boundary=FRAME")
    
    @route('/still')
    def still(self):
        lat = float(request.args.get("lat", 52.26522))
        lon = float(request.args.get("lon", 10.52525))
        zoom = int(request.args.get("zoom", 7))

        rv: RainViewer = self.ctx.get_viewer(PointOfInterest(lat, lon, zoom))
        buffer: Optional[io.BytesIO] = rv.get_next_jpeg_image()
        if buffer is not None:
            return send_file(io.BytesIO(buffer.getvalue()), mimetype='image/jpeg')
        return ('', 204)