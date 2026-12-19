"""AI-Generated Environmental Quiz Engine for EcoQuest AI.

Combines parametric quantitative sustainability scenario generators and domain
knowledge synthesis (with optional Gemini API enhancement when configured) to
generate unique, adaptive environmental quizzes.
"""

from __future__ import annotations

import json
import random
import uuid
from typing import Any

import requests

from config import Config

QUIZ_TOPICS = {
    "all": "Mixed Sustainability & Climate",
    "climate_change": "Climate Science & Carbon Footprint",
    "circular_economy": "Recycling & Circular Economy",
    "clean_energy": "Clean Energy & Efficiency",
    "water_conservation": "Water Stewardship",
    "biodiversity": "Biodiversity & Ecosystems",
}


class EcoQuizGenerator:
    """Generates dynamic environmental quizzes and grades student answers."""

    def __init__(self, gemini_api_key: str | None = None) -> None:
        self.gemini_api_key = gemini_api_key if gemini_api_key is not None else Config.GEMINI_API_KEY

    def generate_quiz(
        self,
        topic: str = "all",
        difficulty: str = "intermediate",
        num_questions: int = 5,
    ) -> dict[str, Any]:
        """Generate a unique quiz session with questions, options, and answer key."""
        topic = topic if topic in QUIZ_TOPICS else "all"
        difficulty = difficulty if difficulty in {"beginner", "intermediate", "advanced"} else "intermediate"
        num_questions = max(3, min(10, int(num_questions)))

        questions: list[dict[str, Any]] = []
        source_engine = "EcoQuest Parametric AI Generator"

        if self.gemini_api_key:
            llm_questions = self._try_gemini_generation(topic, difficulty, num_questions)
            if llm_questions:
                questions = llm_questions
                source_engine = "Gemini Generative AI"

        if not questions:
            questions = self._synthesize_questions(topic, difficulty, num_questions)

        quiz_id = f"quiz_{uuid.uuid4().hex[:12]}"
        return {
            "quiz_id": quiz_id,
            "topic": topic,
            "topic_label": QUIZ_TOPICS[topic],
            "difficulty": difficulty,
            "source_engine": source_engine,
            "points_per_correct": {"beginner": 15, "intermediate": 20, "advanced": 30}[difficulty],
            "questions": questions,
        }

    def _try_gemini_generation(self, topic: str, difficulty: str, num_questions: int) -> list[dict[str, Any]] | None:
        """Optionally call Gemini REST API when GEMINI_API_KEY is configured."""
        try:
            prompt = (
                f"Generate {num_questions} multiple-choice environmental education questions "
                f"on topic '{QUIZ_TOPICS[topic]}' at '{difficulty}' difficulty for university students. "
                "Return ONLY valid JSON array of objects with keys: "
                "id, topic, question, options (array of 4 strings), correct_index (0-3), explanation."
            )
            url = (
                "https://generativelanguage.googleapis.com/v1beta/models/"
                f"gemini-2.0-flash:generateContent?key={self.gemini_api_key}"
            )
            resp = requests.post(
                url,
                json={"contents": [{"parts": [{"text": prompt}]}]},
                timeout=8,
            )
            if resp.status_code != 200:
                return None
            text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            cleaned = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            parsed = json.loads(cleaned)
            if isinstance(parsed, list) and len(parsed) >= 3:
                normalized = []
                for idx, item in enumerate(parsed[:num_questions]):
                    if len(item.get("options", [])) == 4 and 0 <= int(item.get("correct_index", -1)) < 4:
                        normalized.append(
                            {
                                "id": f"q_{idx + 1}_{uuid.uuid4().hex[:6]}",
                                "topic": item.get("topic", topic),
                                "question": str(item["question"]),
                                "options": [str(o) for o in item["options"]],
                                "correct_index": int(item["correct_index"]),
                                "explanation": str(item.get("explanation", "")),
                            }
                        )
                return normalized if len(normalized) >= 3 else None
        except Exception:
            return None
        return None

    def _synthesize_questions(self, topic: str, difficulty: str, count: int) -> list[dict[str, Any]]:
        """Generate fresh parametric + conceptual questions tailored to topic & difficulty."""
        rng = random.Random()

        parametric_builders = {
            "climate_change": [self._gen_commute_carbon_q, self._gen_tree_sequestration_q],
            "circular_economy": [self._gen_plastic_recycling_q, self._gen_compost_diversion_q],
            "clean_energy": [self._gen_led_energy_q, self._gen_solar_output_q],
            "water_conservation": [self._gen_water_drip_q, self._gen_reusable_bottle_q],
            "biodiversity": [self._gen_pollinator_habitat_q, self._gen_native_canopy_q],
        }

        conceptual_bank: list[dict[str, Any]] = [
            {
                "topic": "climate_change",
                "difficulty": "beginner",
                "question": "Which greenhouse gas has the largest overall warming contribution from human fossil fuel combustion?",
                "correct": "Carbon dioxide (CO2)",
                "distractors": ["Nitrogen (N2)", "Argon (Ar)", "Helium (He)"],
                "explanation": "CO2 accounts for the majority of anthropogenic greenhouse gas emissions from coal, oil, and natural gas.",
            },
            {
                "topic": "climate_change",
                "difficulty": "intermediate",
                "question": "What does 'Scope 3 emissions' refer to in a university's carbon footprint inventory?",
                "correct": "Indirect emissions across the value chain such as commuting, procurement, and waste",
                "distractors": [
                    "Direct fuel burned in campus boilers only",
                    "Electricity purchased from the local utility grid only",
                    "Natural photosynthesis from campus trees",
                ],
                "explanation": "Scope 1 covers direct on-site emissions, Scope 2 covers purchased electricity/heat, and Scope 3 covers upstream and downstream indirect emissions.",
            },
            {
                "topic": "climate_change",
                "difficulty": "advanced",
                "question": "Why does thawing Arctic permafrost create a dangerous climate feedback loop?",
                "correct": "Microbes decompose thawed organic matter, releasing trapped methane and CO2 that amplify warming",
                "distractors": [
                    "Thawing ice increases surface albedo and reflects more sunlight",
                    "Permafrost absorbs atmospheric ozone directly",
                    "Melting permafrost converts ocean salinity into freshwater clouds",
                ],
                "explanation": "Permafrost holds vast stores of frozen carbon; thawing triggers microbial decomposition releasing CH4 and CO2, accelerating warming.",
            },
            {
                "topic": "circular_economy",
                "difficulty": "beginner",
                "question": "Why should plastic food containers be rinsed before placing them in a recycling bin?",
                "correct": "Food residue can contaminate an entire batch of recyclables and send it to landfill",
                "distractors": [
                    "Water chemically converts PET into aluminum",
                    "Wet paper increases recycling sorting speed",
                    "Rinsing adds weight so trucks burn less fuel",
                ],
                "explanation": "Residue contamination degrades recycled material quality and causes sorting facilities to reject whole bales.",
            },
            {
                "topic": "circular_economy",
                "difficulty": "intermediate",
                "question": "Which waste hierarchy action yields the highest environmental savings before recycling?",
                "correct": "Reducing consumption and reusing existing durable products",
                "distractors": [
                    "Incineration without energy recovery",
                    "Single-use biodegradable packaging",
                    "Compacting mixed waste into landfills",
                ],
                "explanation": "Source reduction and reuse prevent extraction, manufacturing, and transport emissions altogether.",
            },
            {
                "topic": "circular_economy",
                "difficulty": "advanced",
                "question": "Compared to producing virgin aluminum from bauxite ore, recycling aluminum cans saves roughly what share of energy?",
                "correct": "Around 95% of the energy required for virgin production",
                "distractors": ["About 12% of the energy", "Roughly 30% of the energy", "Zero energy savings"],
                "explanation": "Smelting recycled aluminum avoids energy-intensive alumina refining and electrolysis, saving ~95% energy.",
            },
            {
                "topic": "clean_energy",
                "difficulty": "beginner",
                "question": "What is 'phantom' or 'vampire' power in dorms and campus labs?",
                "correct": "Electricity consumed by plugged-in electronics and chargers while in standby mode",
                "distractors": [
                    "Power generated by rooftop wind turbines at night",
                    "Lightning surges stored in campus transformers",
                    "Energy saved by unplugging solar inverters",
                ],
                "explanation": "Standby loads from monitors, chargers, and appliances can account for 5–10% of residential/dorm electricity use.",
            },
            {
                "topic": "clean_energy",
                "difficulty": "intermediate",
                "question": "Why are battery energy storage systems (BESS) critical for high-renewable campus microgrids?",
                "correct": "They store surplus midday solar generation and dispatch power during evening peak demand",
                "distractors": [
                    "They convert alternating current into fossil fuel reserves",
                    "They eliminate the need for power transmission wires",
                    "They increase peak grid carbon intensity",
                ],
                "explanation": "Storage bridges temporal gaps between variable solar/wind supply and campus load curves.",
            },
            {
                "topic": "clean_energy",
                "difficulty": "advanced",
                "question": "What metric measures the lifetime energy produced by a solar panel divided by the energy required to manufacture it?",
                "correct": "Energy Return on Investment (EROI)",
                "distractors": [
                    "Albedo Coefficient",
                    "Biochemical Oxygen Demand (BOD)",
                    "Carbon Cap Ratio",
                ],
                "explanation": "Modern silicon PV panels typically achieve an EROI between 10:1 and 30:1 depending on solar irradiance.",
            },
            {
                "topic": "water_conservation",
                "difficulty": "beginner",
                "question": "Which campus landscaping practice cuts outdoor irrigation water demand the most?",
                "correct": "Planting drought-tolerant native species with organic mulch",
                "distractors": [
                    "Watering manicured turf lawns at midday",
                    "Replacing soil beds with dark asphalt",
                    "Installing decorative open evaporation fountains",
                ],
                "explanation": "Native plants are adapted to local rainfall, and mulch suppresses soil moisture evaporation.",
            },
            {
                "topic": "water_conservation",
                "difficulty": "intermediate",
                "question": "How do permeable campus walkways and bioswales protect urban waterways?",
                "correct": "They infiltrate stormwater into soil and filter pollutants instead of overwhelming storm drains",
                "distractors": [
                    "They speed up surface runoff into rivers during storms",
                    "They block groundwater aquifers from recharging",
                    "They increase urban heat island temperatures",
                ],
                "explanation": "Green infrastructure slows runoff, recharges groundwater, and traps sediment and heavy metals.",
            },
            {
                "topic": "water_conservation",
                "difficulty": "advanced",
                "question": "What is 'greywater' in sustainable campus building design?",
                "correct": "Relatively clean wastewater from sinks, showers, and laundry reused for irrigation or toilet flushing",
                "distractors": [
                    "Untreated sewage containing industrial solvents",
                    "Distilled rainwater collected directly from clouds",
                    "Cooling water contaminated with heavy metals",
                ],
                "explanation": "Greywater excludes blackwater (toilet waste) and can safely reduce potable water demand by 30–50% when treated.",
            },
            {
                "topic": "biodiversity",
                "difficulty": "beginner",
                "question": "Why are pollinator gardens with native wildflowers valuable on college campuses?",
                "correct": "They support native bees, butterflies, and food-web resilience across fragmented urban areas",
                "distractors": [
                    "They eliminate all soil microorganisms",
                    "They require weekly synthetic pesticide spraying",
                    "They reduce oxygen production on campus",
                ],
                "explanation": "Urban pollinator corridors provide nectar and nesting habitats essential for biodiversity.",
            },
            {
                "topic": "biodiversity",
                "difficulty": "intermediate",
                "question": "How does composting food scraps benefit both climate and soil biodiversity?",
                "correct": "It avoids anaerobic landfill methane emissions while returning humus and nutrients to soil microbes",
                "distractors": [
                    "It converts organic matter into synthetic microplastics",
                    "It sterilizes soil by removing all fungi and earthworms",
                    "It increases nitrate runoff into nearby streams",
                ],
                "explanation": "Aerobic composting prevents CH4 generation in landfills and builds living, carbon-rich topsoil.",
            },
            {
                "topic": "biodiversity",
                "difficulty": "advanced",
                "question": "What is the 'urban heat island' mitigation mechanism of multi-layered campus tree canopies?",
                "correct": "Shading surfaces and cooling ambient air through evapotranspiration",
                "distractors": [
                    "Trapping infrared radiation beneath concrete pavements",
                    "Releasing heat from tree roots into storm sewers",
                    "Increasing wind friction to raise air temperature",
                ],
                "explanation": "Trees lower surface temperatures via shade and convert solar radiation into latent heat through transpiration.",
            },
        ]

        selected_topics = (
            list(parametric_builders.keys())
            if topic == "all"
            else [topic]
        )

        # Build candidate pool: ~half parametric, ~half conceptual
        candidates: list[dict[str, Any]] = []
        for t in selected_topics:
            for builder in parametric_builders[t]:
                candidates.append(builder(rng, difficulty))

        matching_concepts = [
            c for c in conceptual_bank
            if c["topic"] in selected_topics and (difficulty == "intermediate" or c["difficulty"] == difficulty or topic != "all")
        ]
        if len(matching_concepts) < count:
            matching_concepts = [c for c in conceptual_bank if c["topic"] in selected_topics]

        rng.shuffle(matching_concepts)
        for item in matching_concepts:
            candidates.append(self._format_question(rng, item["topic"], item["question"], item["correct"], item["distractors"], item["explanation"]))

        rng.shuffle(candidates)
        # Ensure unique questions up to count
        return candidates[:count]

    @staticmethod
    def _format_question(
        rng: random.Random,
        topic: str,
        question: str,
        correct: str,
        distractors: list[str],
        explanation: str,
    ) -> dict[str, Any]:
        options = [correct] + list(distractors[:3])
        rng.shuffle(options)
        correct_index = options.index(correct)
        return {
            "id": f"q_{uuid.uuid4().hex[:8]}",
            "topic": topic,
            "question": question,
            "options": options,
            "correct_index": correct_index,
            "explanation": explanation,
        }

    def _gen_commute_carbon_q(self, rng: random.Random, difficulty: str) -> dict[str, Any]:
        km_per_day = rng.choice([4, 6, 8, 10, 12])
        days = rng.choice([10, 15, 20, 25]) if difficulty != "beginner" else 5
        factor = 0.21  # kg CO2 per km for average petrol car
        saved = round(km_per_day * days * factor, 1)
        return self._format_question(
            rng,
            "climate_change",
            f"A student cycles {km_per_day} km/day to campus instead of driving a petrol car (0.21 kg CO2/km) for {days} days. How much CO2 is avoided?",
            f"{saved} kg CO2",
            [
                f"{round(saved * 0.4, 1)} kg CO2",
                f"{round(saved * 2.2, 1)} kg CO2",
                f"{round(km_per_day * days, 1)} kg CO2",
            ],
            f"{km_per_day} km/day × {days} days × 0.21 kg CO2/km = {saved} kg CO2 avoided.",
        )

    def _gen_tree_sequestration_q(self, rng: random.Random, difficulty: str) -> dict[str, Any]:
        trees = rng.choice([5, 8, 10, 12, 15])
        years = rng.choice([3, 4, 5]) if difficulty != "beginner" else 2
        rate = 21  # ~21 kg CO2/year per mature tree
        total = trees * years * rate
        return self._format_question(
            rng,
            "climate_change",
            f"If a healthy campus tree absorbs roughly 21 kg of CO2 per year, how much CO2 will {trees} planted trees absorb over {years} years once established?",
            f"{total} kg CO2",
            [
                f"{int(total * 0.5)} kg CO2",
                f"{int(total * 1.8)} kg CO2",
                f"{trees * rate} kg CO2",
            ],
            f"{trees} trees × {years} years × 21 kg/tree/year = {total} kg CO2.",
        )

    def _gen_plastic_recycling_q(self, rng: random.Random, difficulty: str) -> dict[str, Any]:
        bottles = rng.choice([20, 30, 40, 50])
        co2_per_bottle = 0.08  # kg CO2 saved per recycled PET bottle
        saved = round(bottles * co2_per_bottle, 1)
        return self._format_question(
            rng,
            "circular_economy",
            f"Recycling one 500 ml PET plastic bottle saves ~0.08 kg of CO2 compared to virgin plastic. How much CO2 does a dorm save by recycling {bottles} bottles?",
            f"{saved} kg CO2",
            [
                f"{round(saved * 3, 1)} kg CO2",
                f"{round(saved * 0.25, 1)} kg CO2",
                f"{round(bottles * 0.5, 1)} kg CO2",
            ],
            f"{bottles} bottles × 0.08 kg CO2/bottle = {saved} kg CO2 saved.",
        )

    def _gen_compost_diversion_q(self, rng: random.Random, difficulty: str) -> dict[str, Any]:
        kg_scraps = rng.choice([10, 15, 20, 25])
        weeks = rng.choice([4, 6, 8]) if difficulty != "beginner" else 2
        total_kg = kg_scraps * weeks
        co2e = round(total_kg * 0.9, 1)
        return self._format_question(
            rng,
            "circular_economy",
            f"A hostel composting bin diverts {kg_scraps} kg of food scraps per week for {weeks} weeks. If each kg diverted avoids 0.9 kg CO2e of landfill methane, what is the total CO2e avoided?",
            f"{co2e} kg CO2e",
            [
                f"{round(co2e * 0.3, 1)} kg CO2e",
                f"{round(co2e * 2.5, 1)} kg CO2e",
                f"{round(total_kg * 0.1, 1)} kg CO2e",
            ],
            f"{kg_scraps} kg/week × {weeks} weeks × 0.9 kg CO2e/kg = {co2e} kg CO2e avoided.",
        )

    def _gen_led_energy_q(self, rng: random.Random, difficulty: str) -> dict[str, Any]:
        bulbs = rng.choice([10, 15, 20, 25])
        hours = rng.choice([100, 150, 200])
        watts_saved = 50  # 60W incandescent -> 10W LED
        kwh_saved = round((bulbs * watts_saved * hours) / 1000.0, 1)
        return self._format_question(
            rng,
            "clean_energy",
            f"Replacing {bulbs} 60W incandescent bulbs with 10W LEDs saves 50W per bulb. How many kWh of electricity are saved after {hours} hours of use?",
            f"{kwh_saved} kWh",
            [
                f"{round(kwh_saved * 10, 1)} kWh",
                f"{round(kwh_saved * 0.2, 1)} kWh",
                f"{round(kwh_saved * 2.4, 1)} kWh",
            ],
            f"{bulbs} bulbs × 50W × {hours}h ÷ 1000 = {kwh_saved} kWh saved.",
        )

    def _gen_solar_output_q(self, rng: random.Random, difficulty: str) -> dict[str, Any]:
        kw = rng.choice([4, 5, 6, 8])
        sun_hours = rng.choice([4, 5, 6])
        days = rng.choice([10, 20, 30]) if difficulty != "beginner" else 5
        kwh = kw * sun_hours * days
        return self._format_question(
            rng,
            "clean_energy",
            f"A {kw} kW campus rooftop solar array receives {sun_hours} peak sun hours per day. How much clean electricity does it generate in {days} days?",
            f"{kwh} kWh",
            [
                f"{int(kwh * 0.4)} kWh",
                f"{int(kwh * 2.5)} kWh",
                f"{kw * days} kWh",
            ],
            f"{kw} kW × {sun_hours} hours/day × {days} days = {kwh} kWh.",
        )

    def _gen_water_drip_q(self, rng: random.Random, difficulty: str) -> dict[str, Any]:
        liters_per_day = rng.choice([12, 15, 18, 24])
        days = rng.choice([15, 20, 30])
        saved = liters_per_day * days
        return self._format_question(
            rng,
            "water_conservation",
            f"A leaking campus tap wastes {liters_per_day} liters of water per day. Fixing it immediately saves how much water over {days} days?",
            f"{saved} liters",
            [
                f"{int(saved * 0.25)} liters",
                f"{int(saved * 2)} liters",
                f"{liters_per_day + days} liters",
            ],
            f"{liters_per_day} L/day × {days} days = {saved} liters conserved.",
        )

    def _gen_reusable_bottle_q(self, rng: random.Random, difficulty: str) -> dict[str, Any]:
        students = rng.choice([25, 40, 50, 60])
        days = rng.choice([5, 10, 20])
        avoided = students * days
        return self._format_question(
            rng,
            "water_conservation",
            f"If {students} students each replace 1 single-use bottled water purchase per day with a refillable bottle for {days} campus days, how many disposable bottles are avoided?",
            f"{avoided} bottles",
            [
                f"{int(avoided * 0.5)} bottles",
                f"{int(avoided * 3)} bottles",
                f"{students + days} bottles",
            ],
            f"{students} students × 1 bottle/day × {days} days = {avoided} single-use bottles avoided.",
        )

    def _gen_pollinator_habitat_q(self, rng: random.Random, difficulty: str) -> dict[str, Any]:
        plots = rng.choice([3, 4, 5, 6])
        sq_m = rng.choice([12, 15, 20])
        total = plots * sq_m
        return self._format_question(
            rng,
            "biodiversity",
            f"A student eco-club converts {plots} unused lawn strips of {sq_m} m² each into native wildflower pollinator patches. What is the total new habitat area created?",
            f"{total} m²",
            [
                f"{plots + sq_m} m²",
                f"{total * 2} m²",
                f"{int(total * 0.5)} m²",
            ],
            f"{plots} strips × {sq_m} m² = {total} m² of restored pollinator habitat.",
        )

    def _gen_native_canopy_q(self, rng: random.Random, difficulty: str) -> dict[str, Any]:
        temp_drop = rng.choice([2, 3, 4])
        baseline = rng.choice([34, 36, 38])
        shaded = baseline - temp_drop
        return self._format_question(
            rng,
            "biodiversity",
            f"An unshaded campus courtyard reaches {baseline}°C in summer. Adding native shade trees reduces ambient air temperature by {temp_drop}°C via shade and evapotranspiration. What is the cooled temperature?",
            f"{shaded}°C",
            [
                f"{baseline + temp_drop}°C",
                f"{baseline - temp_drop * 3}°C",
                f"{baseline}°C",
            ],
            f"{baseline}°C − {temp_drop}°C cooling from canopy shade & evapotranspiration = {shaded}°C.",
        )
