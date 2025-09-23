import os
import re
import io
import base64
from flask import Flask, render_template, jsonify, send_file, request

import rasterio
from rasterio.warp import calculate_default_transform, reproject
from rasterio.enums import Resampling 
import rasterio.transform

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors

app = Flask(__name__)

# --- Configuration ---
DATA_DIR = os.path.join('static', 'data')
POLLUTANT_CONFIG = {
    'NO2': {'cmap': 'plasma', 'thresholds': {'Good': 5e14, 'Moderate': 1.5e15, 'Unhealthy': 3e15}},
    'HCHO': {'cmap': 'viridis', 'thresholds': {'Good': 5e14, 'Moderate': 1.5e15, 'Unhealthy': 3e15}}
}

# Adjust these values to manually shift the map overlay.
# Negative LAT moves it DOWN, negative LON moves it LEFT.
LAT_OFFSET = -0.5
LON_OFFSET = 0.0

def parse_date_from_filename(filename):
    """Extracts the date (YYYY-MM-DD) from a filename."""
    match = re.search(r'(\d{4}-\d{2}-\d{2})', filename)
    return match.group(1) if match else None

@app.route('/')
def index():
    """Renders the main dashboard page."""
    return render_template('index.html')

@app.route('/api/available_data')
def get_available_data():
    """Scans the data directory and returns a list of available pollutants and dates."""
    available_data = {}
    pollutants = [p for p in os.listdir(DATA_DIR) if os.path.isdir(os.path.join(DATA_DIR, p))]
    
    for pollutant in pollutants:
        pollutant_dir = os.path.join(DATA_DIR, pollutant)
        files = [f for f in os.listdir(pollutant_dir) if f.endswith('.tif')]
        dates = sorted([parse_date_from_filename(f) for f in files if parse_date_from_filename(f)])
        available_data[pollutant] = dates
        
    return jsonify(available_data)

@app.route('/api/image_data/<pollutant>/<date>')
def get_image_data(pollutant, date):
    """
    Reads, warps, and converts a GeoTIFF to a PNG, returning it with corrected bounds
    and proper transparency.
    """
    filename = f"{pollutant}_India_7DayMedian_{date}.tif"
    filepath = os.path.join(DATA_DIR, pollutant, filename)

    if not os.path.exists(filepath):
        return jsonify({"error": "File not found"}), 404

    try:
        with rasterio.open(filepath) as src:
            if not src.crs:
                raise ValueError("The GeoTIFF file has no CRS information.")
            
            dst_crs = 'EPSG:4326'

            transform, width, height = calculate_default_transform(
                src.crs, dst_crs, src.width, src.height, *src.bounds)

            kwargs = src.meta.copy()
            kwargs.update({
                'crs': dst_crs,
                'transform': transform,
                'width': width,
                'height': height,
                'nodata': 0
            })
            
            warped_data = np.empty((height, width), dtype='float32')

            reproject(
                source=rasterio.band(src, 1),
                destination=warped_data,
                src_transform=src.transform,
                src_crs=src.crs,
                dst_transform=transform,
                dst_crs=dst_crs,
                dst_nodata=0,
                resampling=Resampling.nearest)

            dst_bounds = rasterio.transform.array_bounds(height, width, transform)
            
            south, west, north, east = dst_bounds[1], dst_bounds[0], dst_bounds[3], dst_bounds[2]
            
            south += LAT_OFFSET
            north += LAT_OFFSET
            west += LON_OFFSET
            east += LON_OFFSET
            
            bounds_wgs84 = [[south, west], [north, east]]

            warped_data[warped_data == 0] = np.nan
            
            original_data = src.read(1).astype('float32')
            if src.nodata is not None:
                original_data[original_data == src.nodata] = np.nan
            mean_val = float(np.nanmean(original_data)) if not np.all(np.isnan(original_data)) else 0

            cmap_name = POLLUTANT_CONFIG.get(pollutant, {}).get('cmap', 'viridis')
            
            # Get the colormap and set the color for NaN values to fully transparent
            cmap = plt.get_cmap(cmap_name)
            cmap.set_bad(color=(0, 0, 0, 0))
            
            # Generate the PNG image using Matplotlib
            fig, ax = plt.subplots()
            ax.imshow(warped_data, cmap=cmap)
            ax.axis('off')
            fig.tight_layout(pad=0)
            
            buf = io.BytesIO()
            plt.savefig(buf, format='png', transparent=True, bbox_inches='tight', pad_inches=0)
            plt.close(fig)
            img_base64 = base64.b64encode(buf.getvalue()).decode('utf-8')
            img_src = f"data:image/png;base64,{img_base64}"

            return jsonify({
                "image_src": img_src,
                "bounds": bounds_wgs84,
                "health_value": mean_val
            })
    except Exception as e:
        print(f"CRITICAL ERROR in /api/image_data: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/query_point')
def query_point():
    """Returns the raster value for a given lat/lon point."""
    lat = request.args.get('lat', type=float)
    lon = request.args.get('lon', type=float)
    pollutant = request.args.get('pollutant', type=str)
    date = request.args.get('date', type=str)
    if not all([lat, lon, pollutant, date]):
        return jsonify({"error": "Missing required parameters"}), 400
    filename = f"{pollutant}_India_7DayMedian_{date}.tif"
    filepath = os.path.join(DATA_DIR, pollutant, filename)
    if not os.path.exists(filepath):
        return jsonify({"error": "Data file not found"}), 404
    try:
        with rasterio.open(filepath) as src:
            value = next(src.sample([(lon, lat)]))[0]
            value = float(value) if not np.isnan(value) else None
            return jsonify({
                "value": f"{value:.2e}" if value is not None else "No Data",
                "coordinates": {"lat": lat, "lon": lon}
            })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/legend/<pollutant>')
def get_legend(pollutant):
    """Generates and returns a color bar legend image."""
    cmap_name = POLLUTANT_CONFIG.get(pollutant, {}).get('cmap', 'viridis')
    cmap = plt.get_cmap(cmap_name)
    fig, ax = plt.subplots(figsize=(6, 1))
    norm = mcolors.Normalize(vmin=0, vmax=1)
    cbar = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap),
                        cax=ax, orientation='horizontal')
    cbar.set_label(f'{pollutant} Concentration (molecules/cm²)')
    buf = io.BytesIO()
    plt.savefig(buf, format='png', bbox_inches='tight')
    plt.close(fig)
    buf.seek(0)
    return send_file(buf, mimetype='image/png')

if __name__ == '__main__':
    app.run(debug=True)