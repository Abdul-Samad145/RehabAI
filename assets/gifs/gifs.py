from __future__ import annotations


GIFS = {
    "hip_pain": "https://cdn-prod.medicalnewstoday.com/content/images/articles/325/325377/bridge-stretch-and-exercise-gif-for-hip-pain.gif",
    "knee_arthritis": "https://upload.wikimedia.org/wikipedia/commons/0/05/Knee_extension-CDC_strength_training_for_older_adults.gif",
    "hamstring_strain": "https://movewithnicole.com.au/blog/wp-content/uploads/2025/02/11-Hamstring-Exercises-to-Revitalize-Your-Routine.gif",
    "ankle_sprain": "https://media-cldnry.s-nbcnews.com/image/upload/t_fit-760w,f_auto,q_auto:best/rockcms/2022-06/Toe-to-heel-walks2-14bbd1.gif",
    "shoulder_pain": "https://fitnessprogramer.com/wp-content/uploads/2023/02/pendulum.gif",
    "frozen_shoulder": "https://i.makeagif.com/media/11-10-2015/fKt2dm.gif",
    "high_knee_squat": "https://gymvisual.com/img/p/1/4/9/3/5/14935.gif",
}


DISEASE_TO_PLAN = {
    "high_knee_squat": "knee pain",
    "hip_pain": "knee pain",
    "knee_arthritis": "knee pain",
    "hamstring_strain": "back pain",
    "ankle_sprain": "knee pain",
    "shoulder_pain": "shoulder injury",
    "frozen_shoulder": "shoulder injury",
}

EXERCISE_GIF_HINTS = {
    "squat": "high_knee_squat",
    "step_up": "high_knee_squat",
    "leg_raise": "hip_pain",
    "arm_raise": "shoulder_pain",
    "shoulder_abduction": "shoulder_pain",
    "wall_pushup": "frozen_shoulder",
    "posture_hold": "hip_pain",
    "hip_hinge": "hamstring_strain",
    "gentle_stretch": "hip_pain",
    "range_of_motion": "knee_arthritis",
    "weight_shift": "ankle_sprain",
}

CONDITION_GIF_HINTS = {
    "knee pain": "high_knee_squat",
    "shoulder injury": "shoulder_pain",
    "back pain": "hip_pain",
    "post-surgery recovery": "knee_arthritis",
}


def disease_label(disease_key: str) -> str:
    return disease_key.replace("_", " ").title()


def gif_options() -> list[dict[str, str]]:
    return [
        {
            "key": disease_key,
            "label": disease_label(disease_key),
            "url": url,
            "plan_condition": DISEASE_TO_PLAN.get(disease_key, "back pain"),
        }
        for disease_key, url in GIFS.items()
    ]


def filter_gifs(query: str) -> list[dict[str, str]]:
    query = (query or "").strip().lower()
    options = gif_options()
    if not query:
        return options

    raw_tokens = [token for token in query.replace("_", " ").split() if token]
    specific_tokens = [
        token
        for token in raw_tokens
        if token not in {"pain", "injury", "disease", "after", "before", "type", "area"}
    ]
    tokens = specific_tokens or raw_tokens

    matches = []
    for option in options:
        haystack = f"{option['label'].lower()} {option['key']}"
        score = sum(1 for token in tokens if token in haystack)
        if score:
            matches.append((score, option))

    return [option for _, option in sorted(matches, key=lambda match: match[0], reverse=True)]


def get_gif_option(disease_key: str | None) -> dict[str, str] | None:
    if not disease_key:
        return None
    return next((option for option in gif_options() if option["key"] == disease_key), None)


def reference_gif_for(exercise: dict | None, condition: str | None = None) -> dict[str, str] | None:
    query_bits = []
    if exercise:
        query_bits.extend(
            [
                str(exercise.get("name", "")),
                str(exercise.get("id", "")),
                str(exercise.get("target_joint", "")),
            ]
        )
    if condition:
        query_bits.append(condition)

    matches = filter_gifs(" ".join(query_bits))
    if matches:
        return matches[0]

    if exercise:
        hint_key = EXERCISE_GIF_HINTS.get(str(exercise.get("id", "")))
        hint = get_gif_option(hint_key) if hint_key else None
        if hint:
            return hint

    if condition:
        hint_key = CONDITION_GIF_HINTS.get(condition.lower().strip())
        hint = get_gif_option(hint_key) if hint_key else None
        if hint:
            return hint

    options = gif_options()
    return options[0] if options else None
