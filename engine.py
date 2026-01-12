#engine.py
import pickle
from pathlib import Path
import cv2
import numpy as np 



class ImageEngine:
    def __init__(self, images_dir: str):
        self.images_dir = Path(images_dir)
        if not self.images_dir.exists():
            raise FileNotFoundError(f"Folder does not exist: {self.images_dir}")

        # Collect images (jpg/jpeg; case-insensitive)
        exts = ("*.jpg", "*.jpeg", "*.JPG", "*.JPEG")
        paths = []
        for ext in exts:
            paths.extend(self.images_dir.glob(ext))

        unique = {p.resolve() for p in paths}
        self.image_paths = sorted(unique)

        if not self.image_paths:
            raise FileNotFoundError(f"No .jpg/.jpeg images found in: {self.images_dir}")

        self.current_index = 0
        self.current_path = None
        self.current_image_bgr = None


        self.tolerance = 1
        self.overlay_color_bgr = (0, 0, 255)

        self.pickle_path = str(self.images_dir / "hsv_highlighter.pkl")
        self.multiple_masks = []
        self.current_overlay_bgr = None

        self.diff_thresh = 30
        self.listG = []

        self.current_mask_u8 = None  # (H,W) uint8 0/255

        self.load()  # load first image
        
        

    def count(self) -> int:
        return len(self.image_paths)

    def get_index(self) -> int:
        return self.current_index

    def get_path(self) -> str:
        return str(self.current_path) if self.current_path else ""

    def get_image(self):
        return self.current_image_bgr

    def load(self):
        """Load image at current_index into current_image_bgr."""
        path = self.image_paths[self.current_index]
        img = cv2.imread(str(path))
        if img is None:
            raise RuntimeError(f"cv2.imread failed for: {path}")

        self.current_path = path
        self.current_image_bgr = img
        self.multiple_masks = self.load_masks()
        self.recompute_overlay()

    def next(self):
        """Advance index (wrap-around) and load."""
        self.current_index = (self.current_index + 1) % self.count()
        self.load()

    def prev(self):
        """Go back index (wrap-around) and load."""
        self.current_index = (self.current_index - 1 + self.count()) % self.count()
        self.load()

    def load_masks(self):
        try:
            with open(self.pickle_path, "rb") as f:
                data = pickle.load(f)
            # If file is empty/corrupted or returned None, normalize
            return data if data is not None else []
        except FileNotFoundError:
            return []


    def save_masks(self):
        with open(self.pickle_path, "wb") as f:
            pickle.dump(self.multiple_masks, f)

    def set_tolerance(self, val: int):
        """Tolerance used to build HSV ranges around picked pixel."""
        try:
            val = int(val)
        except Exception:
            val = 1
        self.tolerance = max(1, val)

    def _bgr_to_hsv_pixel(self, bgr_pixel):
        """
        Convert one BGR pixel (uint8 array/list of length 3) to HSV (OpenCV scale).
        Returns: (h, s, v) ints where h in [0..179], s,v in [0..255]
        """
        b, g, r = int(bgr_pixel[0]), int(bgr_pixel[1]), int(bgr_pixel[2])
        px = np.array([[[b, g, r]]], dtype=np.uint8)  # shape (1,1,3)
        hsv = cv2.cvtColor(px, cv2.COLOR_BGR2HSV)[0, 0]
        return int(hsv[0]), int(hsv[1]), int(hsv[2])
    

    def _make_hsv_range(self, h: int, s: int, v: int):
        """
        Create HSV low/high bounds using current tolerance.
        Output format matches your old tool:
        [[lowH, lowS, lowV], [highH, highS, highV]]
        """
        t = self.tolerance

        low_h = max(0, h - t)
        low_s = max(0, s - t)
        low_v = max(0, v - t)

        high_h = min(179, h + t)
        high_s = min(255, s + t)
        high_v = min(255, v + t)

        return [[low_h, low_s, low_v], [high_h, high_s, high_v]]
    
    def pick_at(self, x: int, y: int):
        """
        Called when user clicks on the image at (x,y) in image pixel coords.
        Adds a new HSV range mask and saves to pickle.
        """
        img = self.current_image_bgr
        if img is None:
            return

        h, w = img.shape[:2]
        if not (0 <= x < w and 0 <= y < h):
            return

        bgr = img[y, x]
        hh, ss, vv = self._bgr_to_hsv_pixel(bgr)
        new_mask = self._make_hsv_range(hh, ss, vv)

        if self.multiple_masks is None:
            self.multiple_masks = []
        self.multiple_masks = self._merge_new_mask(new_mask, self.multiple_masks)
        self.multiple_masks = self._merge_within_list(self.multiple_masks)

        self.save_masks()
        self.recompute_overlay()


    def recompute_overlay(self):
        """
        Build a combined mask from self.multiple_masks and create an overlay image.
        Stores result in self.current_overlay_bgr.
        """
        img = self.current_image_bgr
        if img is None:
            self.current_overlay_bgr = None
            return

        masks = self.multiple_masks or []

        # Convert image to HSV once
        hsv_img = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)

        # Combined binary mask (H,W)
        combined = np.zeros(img.shape[:2], dtype=np.uint8)

        for m in masks:
            low = np.array(m[0], dtype=np.uint8)
            high = np.array(m[1], dtype=np.uint8)
            temp = cv2.inRange(hsv_img, low, high)
            combined = cv2.bitwise_or(combined, temp)

        # Create colored overlay only where mask is on
        color_layer = np.zeros_like(img)
        color_layer[:] = self.overlay_color_bgr
        color_layer = cv2.bitwise_and(color_layer, color_layer, mask=combined)

        # Blend with original (similar feel to your old tool)
        self.current_overlay_bgr = cv2.addWeighted(img, 0.9, color_layer, 0.9, 0.0)
        self.current_mask_u8 = combined


    def get_original_bgr(self):
        return self.current_image_bgr

    def get_overlay_bgr(self):
        return self.current_overlay_bgr
    
    def undo(self):
        """Remove last added HSV range (if any), then save + recompute."""
        if self.multiple_masks:
            self.multiple_masks.pop()
            self.save_masks()
        self.recompute_overlay()

    def reset_masks(self):
        """Clear all HSV ranges, save empty list, recompute."""
        self.multiple_masks = []
        self.save_masks()
        self.recompute_overlay()
        self.listG = []


    def _merge_new_mask(self, masks, mask_list):
        """
        If new_mask is close to an existing mask (within diff_thresh), expand that mask.
        Otherwise append new_mask.
        """
        append_new_masks = 0

        low_h1, low_s1, low_v1 = masks[0]
        high_h1, high_s1, high_v1 = masks[1]

        if len(mask_list) > 0:
            for item in mask_list:
                # ensure mutable lists
                item[0] = list(item[0])
                item[1] = list(item[1])

                low_h, low_s, low_v = item[0]
                high_h, high_s, high_v = item[1]

                compare_low = lambda low_x, low_x1: low_x1 if (low_x - low_x1) < self.diff_thresh and (low_x - low_x1) > 0 else low_x
                compare_high = lambda high_x, high_x1: high_x if (high_x - high_x1) < self.diff_thresh and (high_x - high_x1) > 0 else high_x1

                close = (
                    abs(low_h - low_h1) < self.diff_thresh and abs(high_h - high_h1) < self.diff_thresh and
                    abs(low_s - low_s1) < self.diff_thresh and abs(high_s - high_s1) < self.diff_thresh and
                    abs(low_v - low_v1) < self.diff_thresh and abs(high_v - high_v1) < self.diff_thresh
                )

                if close:
                    low_h = compare_low(low_h, low_h1)
                    low_s = compare_low(low_s, low_s1)
                    low_v = compare_low(low_v, low_v1)

                    high_h = compare_high(high_h, high_h1)
                    high_s = compare_high(high_s, high_s1)
                    high_v = compare_high(high_v, high_v1)

                    item[0] = [low_h, low_s, low_v]
                    item[1] = [high_h, high_s, high_v]
                    append_new_masks += 1

        if append_new_masks == 0:
            mask_list.append(masks)

        return mask_list
    
    def _merge_within_list(self, mask_list):
        """
        Merge overlapping/close HSV ranges inside the list based on diff_thresh.
        """
        from copy import deepcopy

        low, high = 0, 1
        h, s, v = 0, 1, 2

        temp = deepcopy(mask_list)
        remove_idx = set()

        for i_idx, i in enumerate(temp):
            if i_idx in remove_idx:
                continue

            low_h1, low_s1, low_v1 = i[low][h], i[low][s], i[low][v]
            high_h1, high_s1, high_v1 = i[high][h], i[high][s], i[high][v]

            for j_idx in range(i_idx + 1, len(temp)):
                if j_idx in remove_idx:
                    continue

                j = temp[j_idx]
                low_h2, low_s2, low_v2 = j[low][h], j[low][s], j[low][v]
                high_h2, high_s2, high_v2 = j[high][h], j[high][s], j[high][v]

                close = (
                    abs(low_h1 - low_h2) < self.diff_thresh and abs(high_h1 - high_h2) < self.diff_thresh and
                    abs(low_s1 - low_s2) < self.diff_thresh and abs(high_s1 - high_s2) < self.diff_thresh and
                    abs(low_v1 - low_v2) < self.diff_thresh and abs(high_v1 - high_v2) < self.diff_thresh
                )

                if close:
                    # merge into i
                    i[low] = [min(low_h1, low_h2), min(low_s1, low_s2), min(low_v1, low_v2)]
                    i[high] = [max(high_h1, high_h2), max(high_s1, high_s2), max(high_v1, high_v2)]
                    remove_idx.add(j_idx)

                    # refresh i's values for further merges
                    low_h1, low_s1, low_v1 = i[low][h], i[low][s], i[low][v]
                    high_h1, high_s1, high_v1 = i[high][h], i[high][s], i[high][v]

        for ix in sorted(remove_idx, reverse=True):
            del temp[ix]

        return temp
    
    def hsv_(self, hsv_triplet):
        # hsv_triplet is (h,s,v)
        self.listG.append(list(hsv_triplet))
        # dedupe while keeping order
        self.listG = [x for i, x in enumerate(self.listG) if x not in self.listG[:i]]

    def hsv_ranging(self, hsv_values):
        last = hsv_values[-1]
        t = self.tolerance

        low = (last[0] - t, last[1] - t, last[2] - t)
        high = (last[0] + t, last[1] + t, last[2] + t)

        # Build all points in the cube, then clamp and take min/max like your original
        ranges = []
        for i in range(low[0], high[0] + 1):
            for j in range(low[1], high[1] + 1):
                for k in range(low[2], high[2] + 1):
                    if 0 <= i <= 179 and 0 <= j <= 255 and 0 <= k <= 255:
                        ranges.append((i, j, k))

        if not ranges:
            # fallback: clamp last directly
            lh = max(0, min(179, last[0]))
            ls = max(0, min(255, last[1]))
            lv = max(0, min(255, last[2]))
            return [[lh, ls, lv], [lh, ls, lv]]

        mn = list(map(int, min(ranges)))
        mx = list(map(int, max(ranges)))
        return [mn, mx]
    
    def get_mask_preview_bgr(self, color=(0,0,255)):
        """
        Returns a black canvas with RGB pixel from left panel.
        """
        if self.current_mask_u8 is None or self.current_image_bgr is None:
            return None

        return cv2.bitwise_and(self.current_image_bgr, self.current_image_bgr, mask=self.current_mask_u8)











