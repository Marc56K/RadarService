from tile_utils import TileCoord


def get_osm_tile_url(coords: TileCoord) -> str:
    return f"https://basemaps.cartocdn.com/rastertiles/voyager/{coords.z}/{coords.x}/{coords.y}@1x.png"
    # return f"https://tile.openstreetmap.org/{coords.z}/{coords.x}/{coords.y}.png"
    # return f"https://tile.memomaps.de/tilegen/{coords.z}/{coords.x}/{coords.y}.png"