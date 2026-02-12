import sys
import math
import numpy as np
from svgpathtools import svg2paths2, Path, Line, CubicBezier, QuadraticBezier, Arc

# ==========================
# USER SETTINGS
# ==========================

BED_SIZE = 235.0  # mm
FEEDRATE_DRAW = 1500
FEEDRATE_TRAVEL = 3000

Z_PEN_DOWN = 0.0
Z_PEN_UP = 5.0

CURVE_STEPS = 20  # how finely to approximate curves

# ==========================
# HELPER FUNCTIONS
# ==========================

def flatten_segment(segment, steps=CURVE_STEPS):
    """Convert curves/arcs into line segments"""
    points = []
    for t in np.linspace(0, 1, steps):
        pt = segment.point(t)
        points.append((pt.real, pt.imag))
    return points

def flatten_path(path):
    """Convert an SVG path into a list of point lists (subpaths)"""
    subpaths = []
    current = []

    for segment in path:
        pts = flatten_segment(segment)

        if not current:
            current.extend(pts)
        else:
            # If segment start != previous end, new subpath
            if pts[0] != current[-1]:
                subpaths.append(current)
                current = []
            current.extend(pts)

    if current:
        subpaths.append(current)

    return subpaths

def get_svg_bounds(paths):
    xs = []
    ys = []

    for path in paths:
        for segment in path:
            for t in np.linspace(0, 1, 10):
                pt = segment.point(t)
                xs.append(pt.real)
                ys.append(pt.imag)

    return min(xs), max(xs), min(ys), max(ys)

def scale_and_center(subpaths, bounds):
    min_x, max_x, min_y, max_y = bounds

    width = max_x - min_x
    height = max_y - min_y

    scale = min(BED_SIZE / width, BED_SIZE / height)

    scaled_paths = []

    for path in subpaths:
        new_path = []
        for x, y in path:
            x = (x - min_x) * scale
            y = (y - min_y) * scale

            # SVG Y-axis is flipped vs G-code
            y = BED_SIZE - y

            new_path.append((x, y))
        scaled_paths.append(new_path)

    return scaled_paths

# ==========================
# GCODE GENERATION
# ==========================

def generate_gcode(subpaths):
    gcode = []

    gcode.append("G21 ; set units to mm")
    gcode.append("G90 ; absolute positioning")
    gcode.append(f"G0 Z{Z_PEN_UP} F{FEEDRATE_TRAVEL}")

    for path in subpaths:
        if not path:
            continue

        start_x, start_y = path[0]

        # Move to start (pen up)
        gcode.append(f"G0 X{start_x:.3f} Y{start_y:.3f} F{FEEDRATE_TRAVEL}")
        gcode.append(f"G1 Z{Z_PEN_DOWN} F{FEEDRATE_DRAW}")

        # Draw
        for x, y in path[1:]:
            gcode.append(f"G1 X{x:.3f} Y{y:.3f} F{FEEDRATE_DRAW}")

        # Lift pen
        gcode.append(f"G0 Z{Z_PEN_UP} F{FEEDRATE_TRAVEL}")

    gcode.append("G0 X0 Y0")
    gcode.append("M84 ; disable motors")

    return "\n".join(gcode)

# ==========================
# MAIN
# ==========================

def svg_to_gcode(svg_file, output_file):
    paths, attributes, svg_attributes = svg2paths2(svg_file)

    all_subpaths = []

    for path in paths:
        flattened = flatten_path(path)
        all_subpaths.extend(flattened)

    bounds = get_svg_bounds(paths)
    scaled_paths = scale_and_center(all_subpaths, bounds)

    gcode = generate_gcode(scaled_paths)

    with open(output_file, "w") as f:
        f.write(gcode)

    print(f"G-code written to {output_file}")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python svg_to_gcode.py input.svg output.gcode")
        sys.exit(1)

    svg_to_gcode(sys.argv[1], sys.argv[2])
