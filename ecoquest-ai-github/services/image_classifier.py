"""Python-based Computer Vision & ML Image Classifier for EcoQuest AI.

Extracts HSV color distributions, spatial region priors, gradient/edge textures,
and color diversity features using Pillow + NumPy, and classifies uploaded proof
photos using a trained scikit-learn RandomForest pipeline.
"""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from config import Config

ACTIVITY_CATEGORIES = {
    "tree_planting": {
        "label": "Tree Planting & Gardening",
        "tips": "Capture green foliage, saplings, potted plants, or soil/garden beds outdoors.",
    },
    "recycling_waste": {
        "label": "Recycling & Waste Segregation",
        "tips": "Show sorted plastics, paper, cans, or clearly visible recycling bins.",
    },
    "campus_cleanup": {
        "label": "Campus & Park Cleanup",
        "tips": "Include outdoor ground/pathway areas, collection bags, or litter cleanup action.",
    },
    "sustainable_transport": {
        "label": "Green Commute & Cycling",
        "tips": "Capture a bicycle, e-scooter, walking path, or public transit commute.",
    },
    "water_energy_saving": {
        "label": "Water & Energy Conservation",
        "tips": "Show reusable water bottles, solar panels, daylight/off switches, or water savers.",
    },
    "composting_organic": {
        "label": "Composting & Organic Waste",
        "tips": "Show compost bins, organic peels/leaves, mulch, or rich dark soil.",
    },
}

ALL_CLASSES = list(ACTIVITY_CATEGORIES.keys()) + ["non_eco_distractor"]

FEATURE_NAMES = [
    "green_foliage_ratio",
    "sky_water_blue_ratio",
    "earth_soil_brown_ratio",
    "bright_plastic_white_ratio",
    "metallic_gray_ratio",
    "warm_yellow_orange_ratio",
    "top_blue_ratio",
    "top_green_ratio",
    "bottom_soil_ratio",
    "bottom_gray_ratio",
    "center_green_ratio",
    "center_saturation",
    "edge_density",
    "mean_gradient",
    "std_gradient",
    "high_freq_texture",
    "color_diversity",
    "mean_r",
    "mean_g",
    "mean_b",
    "std_rgb",
    "green_dominance",
    "mean_saturation",
    "mean_value",
]


def _rgb_to_hsv_np(rgb: np.ndarray) -> np.ndarray:
    """Vectorized RGB [0..1] to HSV [0..1] conversion."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    maxc = np.max(rgb, axis=-1)
    minc = np.min(rgb, axis=-1)
    v = maxc
    delta = maxc - minc

    s = np.where(maxc > 1e-6, delta / np.maximum(maxc, 1e-6), 0.0)
    h = np.zeros_like(maxc)

    mask = delta > 1e-6
    rc = np.where(mask, (maxc - r) / np.maximum(delta, 1e-6), 0.0)
    gc = np.where(mask, (maxc - g) / np.maximum(delta, 1e-6), 0.0)
    bc = np.where(mask, (maxc - b) / np.maximum(delta, 1e-6), 0.0)

    h = np.where(mask & (r == maxc), bc - gc, h)
    h = np.where(mask & (g == maxc), 2.0 + rc - bc, h)
    h = np.where(mask & (b == maxc), 4.0 + gc - rc, h)
    h = (h / 6.0) % 1.0
    return np.stack([h, s, v], axis=-1)


def compute_dhash(image: Image.Image, hash_size: int = 8) -> str:
    """Compute a 64-bit difference hash (dHash) for duplicate photo detection."""
    gray = image.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = np.asarray(gray, dtype=np.int16)
    diff = pixels[:, 1:] > pixels[:, :-1]
    bits = diff.flatten()
    value = 0
    for bit in bits:
        value = (value << 1) | int(bit)
    return f"{value:016x}"


def extract_visual_features(image: Image.Image) -> tuple[np.ndarray, dict[str, float]]:
    """Extract 24 normalized computer-vision features from a PIL image."""
    resized = image.convert("RGB").resize((160, 160), Image.Resampling.BILINEAR)
    rgb = np.asarray(resized, dtype=np.float32) / 255.0
    hsv = _rgb_to_hsv_np(rgb)

    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]

    green_mask = (h >= 0.19) & (h <= 0.47) & (s >= 0.16) & (v >= 0.14)
    blue_mask = (h >= 0.48) & (h <= 0.72) & (s >= 0.14) & (v >= 0.20)
    brown_mask = (h >= 0.02) & (h <= 0.15) & (s >= 0.16) & (s <= 0.78) & (v >= 0.10) & (v <= 0.68)
    white_mask = (s <= 0.18) & (v >= 0.70)
    gray_mask = (s <= 0.20) & (v >= 0.22) & (v < 0.70)
    warm_mask = (h >= 0.07) & (h <= 0.18) & (s >= 0.34) & (v >= 0.35)

    # Spatial thirds (top 35%, center 40%, bottom 35%)
    top_slice = slice(0, 56)
    mid_slice = slice(48, 112)
    bot_slice = slice(104, 160)

    top_blue_ratio = float(np.mean(blue_mask[top_slice, :]))
    top_green_ratio = float(np.mean(green_mask[top_slice, :]))
    bottom_soil_ratio = float(np.mean(brown_mask[bot_slice, :]))
    bottom_gray_ratio = float(np.mean(gray_mask[bot_slice, :]))
    center_green_ratio = float(np.mean(green_mask[mid_slice, 32:128]))
    center_saturation = float(np.mean(s[mid_slice, 32:128]))

    # Gradients / edges on luminance
    gray = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    gx = np.abs(np.diff(gray, axis=1, prepend=gray[:, :1]))
    gy = np.abs(np.diff(gray, axis=0, prepend=gray[:1, :]))
    grad = np.sqrt(gx * gx + gy * gy)

    edge_density = float(np.mean(grad > 0.08))
    mean_gradient = float(np.mean(grad))
    std_gradient = float(np.std(grad))

    # Local 8x8 block variance as high-frequency texture measure
    blocks = gray.reshape(20, 8, 20, 8).transpose(0, 2, 1, 3).reshape(400, 64)
    high_freq_texture = float(np.mean(np.var(blocks, axis=1)))

    # 4x4x4 RGB color quantization diversity
    q = np.clip((rgb * 4).astype(np.int32), 0, 3)
    bins = q[..., 0] * 16 + q[..., 1] * 4 + q[..., 2]
    color_diversity = float(len(np.unique(bins)) / 64.0)

    mean_r = float(np.mean(rgb[..., 0]))
    mean_g = float(np.mean(rgb[..., 1]))
    mean_b = float(np.mean(rgb[..., 2]))
    std_rgb = float(np.mean(np.std(rgb, axis=(0, 1))))
    green_dominance = float(mean_g - 0.5 * (mean_r + mean_b))

    metrics = {
        "green_foliage_ratio": float(np.mean(green_mask)),
        "sky_water_blue_ratio": float(np.mean(blue_mask)),
        "earth_soil_brown_ratio": float(np.mean(brown_mask)),
        "bright_plastic_white_ratio": float(np.mean(white_mask)),
        "metallic_gray_ratio": float(np.mean(gray_mask)),
        "warm_yellow_orange_ratio": float(np.mean(warm_mask)),
        "top_blue_ratio": top_blue_ratio,
        "top_green_ratio": top_green_ratio,
        "bottom_soil_ratio": bottom_soil_ratio,
        "bottom_gray_ratio": bottom_gray_ratio,
        "center_green_ratio": center_green_ratio,
        "center_saturation": center_saturation,
        "edge_density": edge_density,
        "mean_gradient": mean_gradient,
        "std_gradient": std_gradient,
        "high_freq_texture": high_freq_texture,
        "color_diversity": color_diversity,
        "mean_r": mean_r,
        "mean_g": mean_g,
        "mean_b": mean_b,
        "std_rgb": std_rgb,
        "green_dominance": green_dominance,
        "mean_saturation": float(np.mean(s)),
        "mean_value": float(np.mean(v)),
    }

    vec = np.array([metrics[name] for name in FEATURE_NAMES], dtype=np.float32)
    return vec, metrics


def _build_calibrated_training_data(samples_per_class: int = 220) -> tuple[np.ndarray, np.ndarray]:
    """Build domain-calibrated training vectors for the 6 eco classes + distractor class."""
    rng = np.random.default_rng(42)

    # Prototype (mean, std) per feature for each activity domain
    prototypes: dict[str, dict[str, tuple[float, float]]] = {
        "tree_planting": {
            "green_foliage_ratio": (0.44, 0.14),
            "sky_water_blue_ratio": (0.12, 0.09),
            "earth_soil_brown_ratio": (0.20, 0.10),
            "bright_plastic_white_ratio": (0.06, 0.05),
            "metallic_gray_ratio": (0.06, 0.05),
            "warm_yellow_orange_ratio": (0.04, 0.04),
            "top_blue_ratio": (0.18, 0.14),
            "top_green_ratio": (0.46, 0.16),
            "bottom_soil_ratio": (0.30, 0.14),
            "bottom_gray_ratio": (0.07, 0.06),
            "center_green_ratio": (0.50, 0.16),
            "center_saturation": (0.46, 0.12),
            "edge_density": (0.28, 0.10),
            "mean_gradient": (0.065, 0.025),
            "std_gradient": (0.070, 0.025),
            "high_freq_texture": (0.014, 0.008),
            "color_diversity": (0.46, 0.12),
            "mean_r": (0.33, 0.09),
            "mean_g": (0.48, 0.10),
            "mean_b": (0.28, 0.09),
            "std_rgb": (0.20, 0.05),
            "green_dominance": (0.17, 0.07),
            "mean_saturation": (0.42, 0.11),
            "mean_value": (0.50, 0.10),
        },
        "recycling_waste": {
            "green_foliage_ratio": (0.09, 0.08),
            "sky_water_blue_ratio": (0.24, 0.12),
            "earth_soil_brown_ratio": (0.08, 0.06),
            "bright_plastic_white_ratio": (0.28, 0.12),
            "metallic_gray_ratio": (0.18, 0.10),
            "warm_yellow_orange_ratio": (0.12, 0.09),
            "top_blue_ratio": (0.20, 0.12),
            "top_green_ratio": (0.08, 0.07),
            "bottom_soil_ratio": (0.07, 0.06),
            "bottom_gray_ratio": (0.18, 0.10),
            "center_green_ratio": (0.10, 0.09),
            "center_saturation": (0.38, 0.13),
            "edge_density": (0.24, 0.09),
            "mean_gradient": (0.058, 0.022),
            "std_gradient": (0.068, 0.024),
            "high_freq_texture": (0.012, 0.007),
            "color_diversity": (0.52, 0.13),
            "mean_r": (0.50, 0.11),
            "mean_g": (0.53, 0.10),
            "mean_b": (0.57, 0.11),
            "std_rgb": (0.22, 0.05),
            "green_dominance": (-0.01, 0.05),
            "mean_saturation": (0.33, 0.11),
            "mean_value": (0.64, 0.10),
        },
        "campus_cleanup": {
            "green_foliage_ratio": (0.22, 0.10),
            "sky_water_blue_ratio": (0.14, 0.09),
            "earth_soil_brown_ratio": (0.16, 0.08),
            "bright_plastic_white_ratio": (0.15, 0.08),
            "metallic_gray_ratio": (0.24, 0.11),
            "warm_yellow_orange_ratio": (0.10, 0.08),
            "top_blue_ratio": (0.18, 0.12),
            "top_green_ratio": (0.22, 0.11),
            "bottom_soil_ratio": (0.20, 0.10),
            "bottom_gray_ratio": (0.28, 0.12),
            "center_green_ratio": (0.20, 0.10),
            "center_saturation": (0.30, 0.10),
            "edge_density": (0.26, 0.09),
            "mean_gradient": (0.060, 0.020),
            "std_gradient": (0.065, 0.020),
            "high_freq_texture": (0.015, 0.008),
            "color_diversity": (0.55, 0.12),
            "mean_r": (0.46, 0.09),
            "mean_g": (0.48, 0.09),
            "mean_b": (0.43, 0.09),
            "std_rgb": (0.21, 0.05),
            "green_dominance": (0.03, 0.05),
            "mean_saturation": (0.29, 0.09),
            "mean_value": (0.54, 0.09),
        },
        "sustainable_transport": {
            "green_foliage_ratio": (0.13, 0.09),
            "sky_water_blue_ratio": (0.18, 0.11),
            "earth_soil_brown_ratio": (0.08, 0.06),
            "bright_plastic_white_ratio": (0.14, 0.09),
            "metallic_gray_ratio": (0.38, 0.13),
            "warm_yellow_orange_ratio": (0.08, 0.07),
            "top_blue_ratio": (0.26, 0.14),
            "top_green_ratio": (0.14, 0.10),
            "bottom_soil_ratio": (0.06, 0.05),
            "bottom_gray_ratio": (0.48, 0.15),
            "center_green_ratio": (0.10, 0.08),
            "center_saturation": (0.24, 0.09),
            "edge_density": (0.25, 0.09),
            "mean_gradient": (0.056, 0.020),
            "std_gradient": (0.066, 0.022),
            "high_freq_texture": (0.011, 0.006),
            "color_diversity": (0.44, 0.11),
            "mean_r": (0.44, 0.09),
            "mean_g": (0.46, 0.09),
            "mean_b": (0.48, 0.09),
            "std_rgb": (0.20, 0.05),
            "green_dominance": (0.00, 0.04),
            "mean_saturation": (0.23, 0.09),
            "mean_value": (0.52, 0.09),
        },
        "water_energy_saving": {
            "green_foliage_ratio": (0.08, 0.07),
            "sky_water_blue_ratio": (0.36, 0.13),
            "earth_soil_brown_ratio": (0.05, 0.04),
            "bright_plastic_white_ratio": (0.26, 0.11),
            "metallic_gray_ratio": (0.18, 0.09),
            "warm_yellow_orange_ratio": (0.08, 0.07),
            "top_blue_ratio": (0.38, 0.15),
            "top_green_ratio": (0.07, 0.06),
            "bottom_soil_ratio": (0.04, 0.04),
            "bottom_gray_ratio": (0.16, 0.09),
            "center_green_ratio": (0.07, 0.06),
            "center_saturation": (0.35, 0.12),
            "edge_density": (0.20, 0.08),
            "mean_gradient": (0.048, 0.018),
            "std_gradient": (0.058, 0.020),
            "high_freq_texture": (0.009, 0.005),
            "color_diversity": (0.39, 0.11),
            "mean_r": (0.42, 0.10),
            "mean_g": (0.52, 0.09),
            "mean_b": (0.64, 0.11),
            "std_rgb": (0.21, 0.05),
            "green_dominance": (-0.01, 0.05),
            "mean_saturation": (0.32, 0.10),
            "mean_value": (0.66, 0.10),
        },
        "composting_organic": {
            "green_foliage_ratio": (0.22, 0.10),
            "sky_water_blue_ratio": (0.05, 0.04),
            "earth_soil_brown_ratio": (0.42, 0.13),
            "bright_plastic_white_ratio": (0.05, 0.04),
            "metallic_gray_ratio": (0.10, 0.07),
            "warm_yellow_orange_ratio": (0.14, 0.09),
            "top_blue_ratio": (0.05, 0.05),
            "top_green_ratio": (0.18, 0.10),
            "bottom_soil_ratio": (0.48, 0.14),
            "bottom_gray_ratio": (0.08, 0.06),
            "center_green_ratio": (0.20, 0.10),
            "center_saturation": (0.42, 0.11),
            "edge_density": (0.32, 0.10),
            "mean_gradient": (0.072, 0.024),
            "std_gradient": (0.072, 0.024),
            "high_freq_texture": (0.018, 0.009),
            "color_diversity": (0.45, 0.11),
            "mean_r": (0.42, 0.08),
            "mean_g": (0.36, 0.08),
            "mean_b": (0.22, 0.07),
            "std_rgb": (0.18, 0.05),
            "green_dominance": (0.04, 0.05),
            "mean_saturation": (0.41, 0.10),
            "mean_value": (0.43, 0.09),
        },
        "non_eco_distractor": {
            "green_foliage_ratio": (0.02, 0.02),
            "sky_water_blue_ratio": (0.03, 0.03),
            "earth_soil_brown_ratio": (0.03, 0.03),
            "bright_plastic_white_ratio": (0.06, 0.06),
            "metallic_gray_ratio": (0.12, 0.10),
            "warm_yellow_orange_ratio": (0.03, 0.03),
            "top_blue_ratio": (0.03, 0.03),
            "top_green_ratio": (0.02, 0.02),
            "bottom_soil_ratio": (0.03, 0.03),
            "bottom_gray_ratio": (0.12, 0.10),
            "center_green_ratio": (0.02, 0.02),
            "center_saturation": (0.08, 0.06),
            "edge_density": (0.04, 0.04),
            "mean_gradient": (0.012, 0.010),
            "std_gradient": (0.015, 0.012),
            "high_freq_texture": (0.001, 0.001),
            "color_diversity": (0.10, 0.06),
            "mean_r": (0.35, 0.25),
            "mean_g": (0.32, 0.24),
            "mean_b": (0.34, 0.25),
            "std_rgb": (0.04, 0.03),
            "green_dominance": (-0.02, 0.04),
            "mean_saturation": (0.08, 0.06),
            "mean_value": (0.36, 0.24),
        },
    }

    rows = []
    labels = []
    for cls_name in ALL_CLASSES:
        proto = prototypes[cls_name]
        for _ in range(samples_per_class):
            vec = []
            for feat in FEATURE_NAMES:
                mu, sigma = proto[feat]
                val = float(rng.normal(mu, sigma))
                if feat != "green_dominance":
                    val = float(np.clip(val, 0.0, 1.0))
                else:
                    val = float(np.clip(val, -0.5, 0.5))
                vec.append(val)
            rows.append(vec)
            labels.append(cls_name)

    return np.asarray(rows, dtype=np.float32), np.asarray(labels)


class EcoImageVerifier:
    """AI-based Python image classification & verification engine."""

    def __init__(self, model_path: str | None = None) -> None:
        self.model_path = Path(model_path or Config.CLASSIFIER_MODEL_PATH)
        self.pipeline = self._load_or_train_model()

    def _load_or_train_model(self) -> Pipeline:
        if self.model_path.exists():
            try:
                return joblib.load(self.model_path)
            except Exception:
                pass

        X, y = _build_calibrated_training_data()
        pipeline = Pipeline(
            [
                ("scaler", StandardScaler()),
                (
                    "clf",
                    RandomForestClassifier(
                        n_estimators=140,
                        max_depth=14,
                        min_samples_leaf=2,
                        random_state=42,
                    ),
                ),
            ]
        )
        pipeline.fit(X, y)
        self.model_path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(pipeline, self.model_path)
        return pipeline

    def verify_submission(
        self,
        image_bytes: bytes,
        expected_category: str,
        existing_hashes: set[str] | None = None,
    ) -> dict[str, Any]:
        """Classify an uploaded photo and verify whether it matches expected_category."""
        if expected_category not in ACTIVITY_CATEGORIES:
            raise ValueError(f"Unsupported activity category: {expected_category}")

        try:
            with Image.open(io.BytesIO(image_bytes)) as raw_img:
                img = ImageOps.exif_transpose(raw_img).convert("RGB")
        except (UnidentifiedImageError, OSError) as exc:
            return {
                "verified": False,
                "status": "rejected",
                "predicted_category": "invalid_image",
                "predicted_label": "Unreadable Image",
                "target_category": expected_category,
                "target_confidence": 0.0,
                "top_predictions": [],
                "visual_signals": [],
                "image_hash": "",
                "rejection_reason": f"Uploaded file is not a valid image: {exc}",
            }

        width, height = img.size
        if width < 64 or height < 64:
            return {
                "verified": False,
                "status": "rejected",
                "predicted_category": "low_resolution",
                "predicted_label": "Low Resolution Image",
                "target_category": expected_category,
                "target_confidence": 0.0,
                "top_predictions": [],
                "visual_signals": [f"Resolution: {width}x{height}px (minimum 64x64 required)"],
                "image_hash": "",
                "rejection_reason": "Image resolution is too small for reliable AI verification.",
            }

        img_hash = compute_dhash(img)
        if existing_hashes and img_hash in existing_hashes:
            return {
                "verified": False,
                "status": "rejected",
                "predicted_category": "duplicate_photo",
                "predicted_label": "Duplicate Submission",
                "target_category": expected_category,
                "target_confidence": 0.0,
                "top_predictions": [],
                "visual_signals": ["Perceptual hash matches a previously submitted proof photo."],
                "image_hash": img_hash,
                "rejection_reason": "Duplicate photo detected. Please upload a fresh photo of your activity.",
            }

        features_vec, metrics = extract_visual_features(img)

        # Reject blank/solid-color or extremely low-information images immediately
        if metrics["std_rgb"] < 0.045 or (metrics["edge_density"] < 0.015 and metrics["color_diversity"] < 0.08):
            return {
                "verified": False,
                "status": "rejected",
                "predicted_category": "non_eco_distractor",
                "predicted_label": "Blank / Low-Detail Image",
                "target_category": expected_category,
                "target_confidence": 0.0,
                "top_predictions": [{"category": "non_eco_distractor", "label": "Non-Eco / Blank", "confidence": 96.0}],
                "visual_signals": [
                    f"Color contrast (std): {metrics['std_rgb'] * 100:.1f}% (too low)",
                    f"Edge density: {metrics['edge_density'] * 100:.1f}%",
                ],
                "image_hash": img_hash,
                "rejection_reason": (
                    "The uploaded photo appears blank, blurry, or lacks real-world visual detail. "
                    + ACTIVITY_CATEGORIES[expected_category]["tips"]
                ),
            }

        probs = self.pipeline.predict_proba(features_vec.reshape(1, -1))[0]
        class_names = list(self.pipeline.classes_)
        prob_map = {cls: float(prob) for cls, prob in zip(class_names, probs)}

        # Sort top 3 predictions
        sorted_preds = sorted(prob_map.items(), key=lambda item: item[1], reverse=True)
        top_category, top_prob = sorted_preds[0]
        target_prob = prob_map.get(expected_category, 0.0)

        top_predictions = [
            {
                "category": cls,
                "label": ACTIVITY_CATEGORIES.get(cls, {}).get("label", "Non-Eco / Unrelated"),
                "confidence": round(prob * 100.0, 1),
            }
            for cls, prob in sorted_preds[:3]
        ]

        visual_signals = self._summarize_visual_signals(metrics, width, height)

        # Verification threshold: either top prediction matches expected_category (with >=28% prob)
        # OR target confidence is strong (>=34%) and non_eco_distractor is not dominant.
        distractor_prob = prob_map.get("non_eco_distractor", 0.0)
        is_match = (
            distractor_prob < 0.45
            and (
                (top_category == expected_category and top_prob >= 0.28)
                or (target_prob >= 0.34)
            )
        )

        # Guardrail: category-specific sanity evidence checks so completely wrong color/domain
        # photos cannot pass by chance
        if is_match and not self._passes_domain_guardrail(expected_category, metrics):
            is_match = False

        predicted_label = ACTIVITY_CATEGORIES.get(top_category, {}).get("label", "Non-Eco / Unrelated")
        rejection_reason = None
        if not is_match:
            if top_category == "non_eco_distractor":
                rejection_reason = (
                    "AI classifier detected an indoor/unrelated scene rather than an environmental activity. "
                    + ACTIVITY_CATEGORIES[expected_category]["tips"]
                )
            else:
                rejection_reason = (
                    f"Photo looks closer to '{predicted_label}' ({top_prob * 100:.1f}% confidence) "
                    f"than '{ACTIVITY_CATEGORIES[expected_category]['label']}' ({target_prob * 100:.1f}%). "
                    + ACTIVITY_CATEGORIES[expected_category]["tips"]
                )

        return {
            "verified": is_match,
            "status": "verified" if is_match else "rejected",
            "predicted_category": top_category,
            "predicted_label": predicted_label,
            "target_category": expected_category,
            "target_confidence": round(target_prob * 100.0, 1),
            "top_predictions": top_predictions,
            "visual_signals": visual_signals,
            "image_hash": img_hash,
            "rejection_reason": rejection_reason,
        }

    @staticmethod
    def _passes_domain_guardrail(expected_category: str, m: dict[str, float]) -> bool:
        """Verify minimal physical visual evidence for the claimed eco activity."""
        if expected_category == "tree_planting":
            return (m["green_foliage_ratio"] >= 0.14 or m["green_dominance"] > 0.03) and m["earth_soil_brown_ratio"] + m["green_foliage_ratio"] >= 0.22
        if expected_category == "composting_organic":
            return (m["earth_soil_brown_ratio"] >= 0.14 or m["warm_yellow_orange_ratio"] >= 0.10) and m["edge_density"] >= 0.06
        if expected_category == "water_energy_saving":
            return (m["sky_water_blue_ratio"] + m["bright_plastic_white_ratio"]) >= 0.20
        if expected_category == "recycling_waste":
            return (m["bright_plastic_white_ratio"] + m["sky_water_blue_ratio"] + m["metallic_gray_ratio"] + m["warm_yellow_orange_ratio"]) >= 0.25
        if expected_category == "sustainable_transport":
            return (m["metallic_gray_ratio"] + m["sky_water_blue_ratio"] + m["bottom_gray_ratio"]) >= 0.22
        if expected_category == "campus_cleanup":
            return m["color_diversity"] >= 0.18 and m["edge_density"] >= 0.06
        return True

    @staticmethod
    def _summarize_visual_signals(m: dict[str, float], width: int, height: int) -> list[str]:
        """Generate human-readable CV feature diagnostics for the UI."""
        signals = [f"Image resolution: {width}x{height}px"]
        if m["green_foliage_ratio"] >= 0.12:
            signals.append(f"Vegetation / foliage coverage: {m['green_foliage_ratio'] * 100:.1f}%")
        if m["earth_soil_brown_ratio"] >= 0.10:
            signals.append(f"Soil / organic earth tones: {m['earth_soil_brown_ratio'] * 100:.1f}%")
        if m["sky_water_blue_ratio"] >= 0.10:
            signals.append(f"Blue sky / water / bin tones: {m['sky_water_blue_ratio'] * 100:.1f}%")
        if m["bright_plastic_white_ratio"] >= 0.12:
            signals.append(f"Bright recyclable / reflective surface: {m['bright_plastic_white_ratio'] * 100:.1f}%")
        if m["metallic_gray_ratio"] >= 0.15:
            signals.append(f"Road / metallic structure tones: {m['metallic_gray_ratio'] * 100:.1f}%")

        texture_label = "High" if m["edge_density"] >= 0.20 else ("Moderate" if m["edge_density"] >= 0.09 else "Low")
        signals.append(f"Scene edge & texture complexity: {texture_label} ({m['edge_density'] * 100:.1f}%)")
        return signals
