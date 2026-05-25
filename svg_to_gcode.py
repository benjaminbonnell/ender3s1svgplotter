import sys
import numpy as np
from svgpathtools import svg2paths2

# ==========================
# ENDERS 3 S1 SAFE SETTINGS
# ==========================

BED_SIZE = 200.0  # mm

FEEDRATE_DRAW = 3000     # slower for stability
FEEDRATE_TRAVEL = 4000   # gentle moves

Z_PEN_DOWN = 0.2         # adjust for your marker
Z_PEN_UP = 5.0          # high enough to clear paper

CURVE_STEPS = 20

# Safe printable area (tune if needed)
MARGIN_X = 20.0  # mm
MARGIN_Y = 20.0  # mm

SAFE_WIDTH = BED_SIZE - (2 * MARGIN_X)
SAFE_HEIGHT = BED_SIZE - (2 * MARGIN_Y)


# ==========================
# SVG PROCESSING
# ==========================

def flatten_segment(segment, steps=CURVE_STEPS):
    points = []
    for t in np.linspace(0, 1, steps):
        pt = segment.point(t)
        points.append((pt.real, pt.imag))
    return points

def flatten_path(path):
    subpaths = []
    current = []

    for segment in path:
        pts = flatten_segment(segment)

        if not current:
            current.extend(pts)
        else:
            if pts[0] != current[-1]:
                subpaths.append(current)
                current = []
            current.extend(pts)

    if current:
        subpaths.append(current)

    return subpaths

def get_svg_bounds(paths):
    xs, ys = [], []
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

    # Scale to safe region
    scale = min(SAFE_WIDTH / width, SAFE_HEIGHT / height)

    scaled = []

    # Compute scaled dimensions
    scaled_width = width * scale
    scaled_height = height * scale

    # Center inside safe region
    offset_x = MARGIN_X + (SAFE_WIDTH - scaled_width) / 2
    offset_y = MARGIN_Y + (SAFE_HEIGHT - scaled_height) / 2

    for path in subpaths:
        new_path = []
        for x, y in path:
            x = (x - min_x) * scale
            y = (y - min_y) * scale

            # Flip Y axis
            y = scaled_height - y

            # Apply margin + centering offset
            x += offset_x
            y += offset_y

            new_path.append((x, y))

        scaled.append(new_path)

    return scaled

# ==========================
# GCODE GENERATION
# ==========================

def generate_gcode(subpaths):
    gcode = []

    gcode.append("; Ender 3 S1 Plotter GCode")
    gcode.append("G90 ; absolute positioning")
    gcode.append("M83 ; relative extrusion (safe even if unused)")
    gcode.append("M302 S0 ; allow cold extrusion (safety)")
    gcode.append("G28 ; home all axes")
    gcode.append("G1 Z15 F600 ; lift after homing")
    gcode.append("M420 S0 ; disable bed leveling")
    gcode.append("G92 E0")

    for path in subpaths:
        if not path:
            continue

        start_x, start_y = path[0]

        # Safe travel move
        gcode.append(f"G1 Z{Z_PEN_UP} F600")
        gcode.append(f"G1 X{start_x:.3f} Y{start_y:.3f} F{FEEDRATE_TRAVEL}")

        # Lower pen
        gcode.append(f"G1 Z{Z_PEN_DOWN} F600")

        # Draw
        for x, y in path[1:]:
            gcode.append(f"G1 X{x:.3f} Y{y:.3f} F{FEEDRATE_DRAW}")

        # Lift pen after shape
        gcode.append(f"G1 Z{Z_PEN_UP} F600")

    # Safe finish
    gcode.append("G1 Z15 F600")
    gcode.append("G1 X0 Y0 F2000")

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
