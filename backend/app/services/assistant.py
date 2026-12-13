"""Multilingual voice/chat parser and natural-language explainer for FinShield AI."""

from __future__ import annotations

import re
from typing import Any

from app.schemas import (
    CsvScanResponse,
    EmiCheckResponse,
    LanguageCode,
    MoneyHealthResponse,
    ReasonItem,
    ScamCheckResponse,
)

SPEECH_LOCALE_MAP: dict[LanguageCode, str] = {
    "en": "en-IN",
    "hi": "hi-IN",
    "te": "te-IN",
    "ta": "ta-IN",
    "kn": "kn-IN",
    "mr": "mr-IN",
}


def _extract_amounts(text: str) -> list[float]:
    """Extract numeric amounts including 15k, 1.5 lakh, Rs 350, ₹1,200."""
    cleaned = text.replace(",", "")
    amounts: list[float] = []
    # Match lakh / lac
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(?:lakh|lac|lakhs|lacs)\b", cleaned, flags=re.IGNORECASE):
        amounts.append(float(m.group(1)) * 100000.0)
    # Match k (e.g., 15k)
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*k\b", cleaned, flags=re.IGNORECASE):
        amounts.append(float(m.group(1)) * 1000.0)
    # Standard numbers
    stripped = re.sub(r"\d+(?:\.\d+)?\s*(?:lakh|lac|lakhs|lacs|k)\b", " ", cleaned, flags=re.IGNORECASE)
    for m in re.finditer(r"\b(\d+(?:\.\d+)?)\b", stripped):
        val = float(m.group(1))
        if val > 0:
            amounts.append(val)
    return amounts


def _extract_tenure_months(text: str) -> int:
    m = re.search(r"(\d+)\s*(?:month|months|mo|mahine|माह|महीने|నెల|నెలలు|மாதம்|ತಿಂಗಳು|महिने)", text, flags=re.IGNORECASE)
    if m:
        return max(1, min(120, int(m.group(1))))
    y = re.search(r"(\d+)\s*(?:year|years|yr|saal|साल|సంవత్సరం|ஆண்டு|ವರ್ಷ|वर्ष)", text, flags=re.IGNORECASE)
    if y:
        return max(1, min(240, int(y.group(1)) * 12))
    return 6


def _guess_category(text: str) -> str:
    t = text.lower()
    if any(k in t for k in ("grocer", "sabzi", "kirana", "milk", "ration", "dmart", "सब्जी", "किराना", "కూరగాయలు", "காய்கறி", "ತರಕಾರಿ", "भाजी")):
        return "Groceries & Daily Needs"
    if any(k in t for k in ("food", "swiggy", "zomato", "chai", "tea", "lunch", "dinner", "hotel", "खाना", "चाय", "భోజనం", "టీ", "உணவு", "ಆಹಾರ", "जेवण")):
        return "Food & Tea"
    if any(k in t for k in ("petrol", "fuel", "auto", "uber", "ola", "bus", "metro", "train", "पेट्रोल", "ऑटो", "పెట్రోల్", "ஆட்டோ", "ಪೆಟ್ರೋಲ್", "पेट्रोल")):
        return "Travel & Fuel"
    if any(k in t for k in ("bill", "electricity", "recharge", "gas", "wifi", "rent", "बिजली", "किराया", "కరెంట్", "రెంట్", "பில்", "ಬಿಲ್", "बिल", "भाडे")):
        return "Bills & Rent"
    if any(k in t for k in ("medical", "medicine", "doctor", "hospital", "दवा", "మందులు", "மருந்து", "ಔಷಧಿ", "औषध")):
        return "Medical & Health"
    return "Daily Spend"


def detect_voice_chat_intent(text: str) -> dict[str, Any]:
    """Classify plain-language user message/voice transcript into an actionable intent."""
    t = text.lower()
    amounts = _extract_amounts(text)

    scam_triggers = (
        "kyc", "otp", "upi pin", "qr", "bit.ly", "tinyurl", "http", "blocked", "frozen",
        "lottery", "lucky draw", "anydesk", "teamviewer", "scam", "fraud", "refund", "collect request",
        "verify", "disconnected", "स्कैम", "धोखा", "लिंक", "ओटीपी", "मोసం", "మోసగాడు", "లింక్",
        "மோசடி", "லிங்க்", "ವಂಚನೆ", "ಲಿಂಕ್", "फसवणूक", "लिंक",
    )
    if any(k in t for k in scam_triggers):
        return {
            "intent": "SCAM_CHECK",
            "amount": amounts[0] if amounts else 0.0,
            "tenure": 6,
            "category": "Scam Check",
        }

    emi_triggers = (
        "emi", "loan", "afford", "buy", "installment", "phone", "mobile", "bike", "laptop", "fridge", "tv",
        "खरीद", "किस्त", "लोन", "मोबाइल", "కొనవచ్చా", "ఈఎంఐ", "లోన్", "ఫోన్",
        "வாங்கலாமா", "இஎம்ஐ", "கடன்", "ಖರೀದಿ", "ಇಎಂಐ", "ಲೋನ್", "खरेदी", "हप्ता", "कर्ज",
    )
    if any(k in t for k in emi_triggers) and amounts:
        tenure = _extract_tenure_months(text)
        # Filter out the tenure number if it was picked up as an amount
        price_candidates = [a for a in amounts if a != float(tenure)] or amounts
        return {
            "intent": "EMI_CHECK",
            "amount": max(price_candidates),
            "tenure": tenure,
            "category": "EMI Check",
        }

    income_triggers = (
        "got ", "received", "salary", "credited", "earned", "freelance", "income", "bonus", "pocket money",
        "मिला", "मिले", "सैलरी", "कमाए", "आए", "వచ్చింది", "వచ్చాయి", "జీతం", "సంపాదన",
        "வந்தது", "சம்பளம்", "கிடைத்தது", "ಬಂದಿದೆ", "ಸಂಬಳ", "सिग्ग", "पगार", "मिळाले", "आले",
    )
    if any(k in t for k in income_triggers) and amounts:
        return {
            "intent": "LOG_INCOME",
            "amount": amounts[0],
            "tenure": 6,
            "category": "Extra Income",
        }

    expense_triggers = (
        "spent", "paid", "bought", "expense", "kharch", "kharcha", "diya", "lag", "cost",
        "खर्च", "दिया", "दिए", "लगे", "ఖర్చు", "చెల్లించా", "కొన్నా", "செலவு", "கொடுத்தேன்",
        "ಖರ್ಚು", "ಕೊಟ್ಟೆ", "खर्च", "दिले",
    )
    if amounts and (any(k in t for k in expense_triggers) or len(t.split()) <= 6):
        return {
            "intent": "LOG_EXPENSE",
            "amount": amounts[0],
            "tenure": 6,
            "category": _guess_category(text),
        }

    return {
        "intent": "HEALTH_CHECK",
        "amount": 0.0,
        "tenure": 6,
        "category": "Money Check",
    }


def _fmt_inr(v: float) -> str:
    return f"₹{v:,.0f}"


def localize_money_health(res: MoneyHealthResponse, lang: LanguageCode) -> MoneyHealthResponse:
    if lang == "en":
        return res

    buf = f"{res.cash_buffer_days:.0f}"
    surplus = _fmt_inr(abs(res.monthly_surplus_inr))
    emi_pct = f"{res.emi_to_income_pct:.1f}%"

    headlines: dict[str, dict[LanguageCode, str]] = {
        "SAFE": {
            "hi": "इस महीने आपका बजट और पैसा सुरक्षित है",
            "te": "ఈ నెల మీ డబ్బు పరిస్థితి సురక్షితంగా ఉంది",
            "ta": "இந்த மாதம் உங்கள் பண நிலை பாதுகாப்பாக உள்ளது",
            "kn": "ಈ ತಿಂಗಳು ನಿಮ್ಮ ಹಣದ ಸ್ಥಿತಿ ಸುರಕ್ಷಿತವಾಗಿದೆ",
            "mr": "या महिन्यात तुमची आर्थिक स्थिती सुरक्षित आहे",
        },
        "CAUTION": {
            "hi": "बजट थोड़ा टाइट है — खर्च पर ध्यान रखें",
            "te": "ఈ నెల ఖర్చులు కొంచెం టైట్‌గా ఉన్నాయి — జాగ్రత్తగా ఉండండి",
            "ta": "இந்த மாதம் செலவு சற்று இறுக்கமாக உள்ளது — கவனமாக இருங்கள்",
            "kn": "ಈ ತಿಂಗಳು ಖರ್ಚು ಸ್ವಲ್ಪ ಬಿಗಿಯಾಗಿದೆ — ಎಚ್ಚರದಿಂದಿರಿ",
            "mr": "हा महिना थोडा खर्चिक आहे — खर्चावर लक्ष ठेवा",
        },
        "HIGH_RISK": {
            "hi": "चेतावनी: महीने के अंत में पैसे की तंगी का बड़ा खतरा है",
            "te": "హెచ్చరిక: నెల చివర్లో డబ్బు ఇబ్బంది వచ్చే ప్రమాదం ఎక్కువగా ఉంది",
            "ta": "எச்சரிக்கை: மாத இறுதியில் பணப் பற்றாக்குறை ஏற்படும் அபாயம் உள்ளது",
            "kn": "ಎಚ್ಚರಿಕೆ: ತಿಂಗಳ ಕೊನೆಯಲ್ಲಿ ಹಣದ ಕೊರತೆ ಉಂಟಾಗುವ ಅಪಾಯ ಹೆಚ್ಚು ಇದೆ",
            "mr": "सावधान: महिन्याच्या शेवटी पैशांची चणचण भासण्याचा धोका आहे",
        },
    }

    summaries: dict[LanguageCode, str] = {
        "hi": f"आपकी बचत से लगभग {buf} दिन का खर्च चल सकता है और EMI आपकी आय का {emi_pct} है।",
        "te": f"మీ పొదుపుతో సుమారు {buf} రోజులు నడుస్తుంది మరియు EMI మీ ఆదాయంలో {emi_pct} ఉంది.",
        "ta": f"உங்கள் சேமிப்பு சுமார் {buf} நாட்களுக்கு போதுமானது; EMI உங்கள் வருமானத்தில் {emi_pct} ஆகும்.",
        "kn": f"ನಿಮ್ಮ ಉಳಿತಾಯ ಸುಮಾರು {buf} ದಿನಗಳಿಗೆ ಸಾಕಾಗುತ್ತದೆ ಮತ್ತು EMI ಆದಾಯದ {emi_pct} ಇದೆ.",
        "mr": f"तुमच्या बचतीतून सुमारे {buf} दिवस भागू शकतात आणि EMI तुमच्या उत्पन्नाच्या {emi_pct} आहे.",
    }

    reason_labels: dict[LanguageCode, tuple[str, str, str]] = {
        "hi": (
            f"आपातकालीन बचत: {buf} दिन का बैकअप",
            f"EMI का बोझ: आय का {emi_pct}",
            f"मासिक बचत/कमी: {'+' if res.monthly_surplus_inr >= 0 else '-'}{surplus}",
        ),
        "te": (
            f"అత్యవసర నిల్వ: {buf} రోజుల బఫర్",
            f"EMI భారం: ఆదాయంలో {emi_pct}",
            f"నెలవారీ మిగులు/లోటు: {'+' if res.monthly_surplus_inr >= 0 else '-'}{surplus}",
        ),
        "ta": (
            f"அவசர சேமிப்பு: {buf} நாட்கள் பாதுகாப்பு",
            f"EMI சுமை: வருமானத்தில் {emi_pct}",
            f"மாத மீதி/பற்றாக்குறை: {'+' if res.monthly_surplus_inr >= 0 else '-'}{surplus}",
        ),
        "kn": (
            f"ತುರ್ತು ಉಳಿತಾಯ: {buf} ದಿನಗಳ ಬಫರ್",
            f"EMI ಹೊರೆ: ಆದಾಯದ {emi_pct}",
            f"ತಿಂಗಳ ಉಳಿಕೆ/ಕೊರತೆ: {'+' if res.monthly_surplus_inr >= 0 else '-'}{surplus}",
        ),
        "mr": (
            f"आणीबाणीची बचत: {buf} दिवसांचा आधार",
            f"EMI चा भार: उत्पन्नाच्या {emi_pct}",
            f"मासिक शिल्लक/तूट: {'+' if res.monthly_surplus_inr >= 0 else '-'}{surplus}",
        ),
    }

    tips_map: dict[LanguageCode, list[str]] = {
        "hi": [
            "सैलरी आते ही कम से कम 10% अलग बचत खाते में रखें।",
            "जब तक EMI आय के 35% से कम न हो, नया लोन या EMI न लें।",
        ],
        "te": [
            "జీతం రాగానే కనీసం 10% అత్యవసర పొదుపులో పక్కన పెట్టండి.",
            "EMI ఆదాయంలో 35% కంటే తగ్గే వరకు కొత్త లోన్ లేదా EMI తీసుకోకండి.",
        ],
        "ta": [
            "சம்பளம் வந்தவுடன் குறைந்தது 10% அவசர சேமிப்பில் தனியாக வையுங்கள்.",
            "EMI வருமானத்தின் 35% க்கு கீழ் வரும் வரை புதிய கடன்/EMI எடுக்க வேண்டாம்.",
        ],
        "kn": [
            "ಸಂಬಳ ಬಂದ ತಕ್ಷಣ ಕನಿಷ್ಠ 10% ತುರ್ತು ಉಳಿತಾಯಕ್ಕೆ ತೆಗೆದಿಡಿ.",
            "EMI ಆದಾಯದ 35% ಕ್ಕಿಂತ ಕಡಿಮೆಯಾಗುವವರೆಗೆ ಹೊಸ ಸಾಲ/EMI ತೆಗೆದುಕೊಳ್ಳಬೇಡಿ.",
        ],
        "mr": [
            "पगार आल्यावर किमान 10% रक्कम तातडीच्या बचतीसाठी बाजूला ठेवा.",
            "EMI उत्पन्नाच्या 35% पेक्षा कमी होईपर्यंत नवीन कर्ज किंवा EMI घेऊ नका.",
        ],
    }

    r_titles = reason_labels[lang]
    localized_reasons = [
        ReasonItem(
            title=r_titles[0],
            detail=summaries[lang],
            impact="positive" if res.cash_buffer_days >= 15 else ("warning" if res.cash_buffer_days >= 7 else "danger"),
        ),
        ReasonItem(
            title=r_titles[1],
            detail=r_titles[1],
            impact="positive" if res.emi_to_income_pct <= 35 else ("warning" if res.emi_to_income_pct <= 45 else "danger"),
        ),
        ReasonItem(
            title=r_titles[2],
            detail=r_titles[2],
            impact="positive" if res.monthly_surplus_inr > 0 else "danger",
        ),
    ]

    return res.model_copy(
        update={
            "headline": headlines[res.risk_level][lang],
            "plain_summary": summaries[lang],
            "reasons": localized_reasons,
            "action_tips": tips_map[lang],
        }
    )


def localize_scam_check(res: ScamCheckResponse, lang: LanguageCode) -> ScamCheckResponse:
    if lang == "en":
        return res

    verdicts: dict[str, dict[LanguageCode, str]] = {
        "HIGH_RISK": {
            "hi": "सावधान! यह धोखाधड़ी (Scam) लगता है — लिंक न खोलें और PIN/OTP न दें",
            "te": "జాగ్రత్త! ఇది మోసపూరిత సందేశం — లింక్ నొక్కకండి, PIN/OTP ఇవ్వకండి",
            "ta": "எச்சரிக்கை! இது மோசடி (Scam) போல் தெரிகிறது — லிங்க்/PIN/OTP பகிர வேண்டாம்",
            "kn": "ಎಚ್ಚರಿಕೆ! ಇದು ವಂಚನೆ (Scam) ಎಂದು ತೋರುತ್ತದೆ — ಲಿಂಕ್ ಕ್ಲಿಕ್ ಮಾಡಬೇಡಿ, PIN/OTP ನೀಡಬೇಡಿ",
            "mr": "सावधान! हा फसवणुकीचा (Scam) मेसेज वाटतो — लिंक उघडू नका आणि PIN/OTP देऊ नका",
        },
        "CAUTION": {
            "hi": "संदिग्ध संदेश — पहले आधिकारिक बैंक ऐप में जाकर जांचें",
            "te": "అనుమానాస్పదంగా ఉంది — ముందుగా అధికారిక బ్యాంక్ యాప్‌లో చెక్ చేయండి",
            "ta": "சந்தேகமாக உள்ளது — முதலில் அதிகாரப்பூர்வ வங்கி செயலியில் சரிபார்க்கவும்",
            "kn": "ಸಂದೇಹಾಸ್ಪದವಾಗಿದೆ — ಮೊದಲು ಅಧಿಕೃತ ಬ್ಯಾಂಕ್ ಆ್ಯಪ್‌ನಲ್ಲಿ ಪರಿಶೀಲಿಸಿ",
            "mr": "संशयास्पद मेसेज — आधी अधिकृत बँक अ‍ॅपमध्ये तपासा",
        },
        "SAFE": {
            "hi": "सुरक्षित लगता है — सामान्य बैंक सूचना",
            "te": "సురక్షితంగా కనిపిస్తోంది — సాధారణ బ్యాంక్ సందేశం",
            "ta": "பாதுகாப்பாகத் தெரிகிறது — சாதாரண வங்கி தகவல்",
            "kn": "ಸುರಕ್ಷಿತವಾಗಿ ಕಾಣುತ್ತಿದೆ — ಸಾಮಾನ್ಯ ಬ್ಯಾಂಕ್ ಸಂದೇಶ",
            "mr": "सुरक्षित वाटते — नेहमीचा बँक संदेश",
        },
    }

    todo_map: dict[str, dict[LanguageCode, list[str]]] = {
        "HIGH_RISK": {
            "hi": [
                "पैसे लेने के लिए कभी भी UPI PIN या QR कोड स्कैन नहीं करना होता।",
                "मैसेज के अंदर दिए गए किसी भी लिंक या फोन नंबर पर संपर्क न करें।",
                "धोखाधड़ी होने पर तुरंत 1930 पर कॉल करें।",
            ],
            "te": [
                "డబ్బు రావడానికి ఎప్పుడూ UPI PIN ఎంటర్ చేయాల్సిన అవసరం లేదు.",
                "మెసేజ్‌లోని లింక్‌లను క్లిక్ చేయకండి లేదా ఆ నంబర్‌కు కాల్ చేయకండి.",
                "మోసం జరిగితే వెంటనే 1930కి కాల్ చేయండి.",
            ],
            "ta": [
                "பணம் பெற UPI PIN அல்லது QR ஸ்கேன் செய்ய வேண்டிய அவசியமே இல்லை.",
                "செய்தியில் உள்ள லிங்க் அல்லது எண்ணை அழைக்காதீர்கள்.",
                "மோசடி நடந்தால் உடனே 1930 என்ற எண்ணில் புகார் அளிக்கவும்.",
            ],
            "kn": [
                "ಹಣ ಪಡೆಯಲು ಎಂದಿಗೂ UPI PIN ಹಾಕುವ ಅಥವಾ QR ಸ್ಕ್ಯಾನ್ ಮಾಡುವ ಅಗತ್ಯವಿಲ್ಲ.",
                "ಸಂದೇಶದಲ್ಲಿರುವ ಯಾವುದೇ ಲಿಂಕ್ ಒತ್ತಬೇಡಿ ಮತ್ತು ಕರೆ ಮಾಡಬೇಡಿ.",
                "ವಂಚನೆ ನಡೆದರೆ ತಕ್ಷಣ 1930 ಗೆ ಕರೆ ಮಾಡಿ.",
            ],
            "mr": [
                "पैसे मिळवण्यासाठी कधीही UPI PIN टाकावा लागत नाही किंवा QR स्कॅन करावा लागत नाही.",
                "मेसेजमधील कोणत्याही लिंकवर क्लिक करू नका किंवा दिलेल्या नंबरवर कॉल करू नका.",
                "फसवणूक झाल्यास ताबडतोब 1930 वर कॉल करा.",
            ],
        },
        "CAUTION": {
            "hi": ["सीधे अपना आधिकारिक बैंक/UPI ऐप खोलकर ही जांचें।"],
            "te": ["నేరుగా మీ అధికారిక బ్యాంక్/UPI యాప్ ఓపెన్ చేసి చెక్ చేయండి."],
            "ta": ["நேரடியாக உங்கள் அதிகாரப்பூர்வ வங்கி/UPI செயலியைத் திறந்து சரிபார்க்கவும்."],
            "kn": ["ನೇರವಾಗಿ ನಿಮ್ಮ ಅಧಿಕೃತ ಬ್ಯಾಂಕ್/UPI ಆ್ಯಪ್ ತೆರೆದು ಪರಿಶೀಲಿಸಿ."],
            "mr": ["थेट तुमचे अधिकृत बँक/UPI अ‍ॅप उघडून खात्री करा."],
        },
        "SAFE": {
            "hi": ["OTP, CVV और UPI PIN कभी किसी के साथ साझा न करें।"],
            "te": ["OTP, CVV మరియు UPI PIN ఎవరితోనూ పంచుకోకండి."],
            "ta": ["OTP, CVV மற்றும் UPI PIN-ஐ யாருடனும் பகிராதீர்கள்."],
            "kn": ["OTP, CVV ಮತ್ತು UPI PIN ಅನ್ನು ಯಾರೊಂದಿಗೂ ಹಂಚಿಕೊಳ್ಳಬೇಡಿ."],
            "mr": ["OTP, CVV आणि UPI PIN कधीही कोणाशीही शेअर करू नका."],
        },
    }

    return res.model_copy(
        update={
            "verdict": verdicts[res.risk_level][lang],
            "plain_summary": verdicts[res.risk_level][lang],
            "red_flags": [
                ReasonItem(
                    title=verdicts[res.risk_level][lang],
                    detail=todo_map[res.risk_level][lang][0],
                    impact="danger" if res.risk_level == "HIGH_RISK" else ("warning" if res.risk_level == "CAUTION" else "positive"),
                )
            ]
            if res.red_flags
            else res.red_flags,
            "what_to_do": todo_map[res.risk_level][lang],
        }
    )


def localize_emi_check(res: EmiCheckResponse, lang: LanguageCode) -> EmiCheckResponse:
    if lang == "en":
        return res

    emi_s = _fmt_inr(res.new_emi_inr)
    tot_s = _fmt_inr(res.total_emi_inr)
    pct_s = f"{res.emi_to_income_pct:.1f}%"
    buf_s = f"{res.buffer_days_after_purchase:.0f}"
    int_s = _fmt_inr(res.total_interest_inr)

    verdicts: dict[str, dict[LanguageCode, str]] = {
        "SAFE": {
            "hi": f"खरीद सकते हैं — नई EMI {emi_s}/माह (कुल EMI {pct_s}) आपके बजट में फिट है",
            "te": f"కొనవచ్చు — కొత్త EMI నెలకు {emi_s} (మొత్తం {pct_s}) మీ బడ్జెట్‌లో సరిపోతుంది",
            "ta": f"வாங்கலாம் — புதிய EMI மாதம் {emi_s} (மொத்தம் {pct_s}) உங்கள் பட்ஜெட்டுக்குள் உள்ளது",
            "kn": f"ಖರೀದಿಸಬಹುದು — ಹೊಸ EMI ತಿಂಗಳಿಗೆ {emi_s} (ಒಟ್ಟು {pct_s}) ನಿಮ್ಮ ಬಜೆಟ್‌ಗೆ ಸರಿಹೊಂದುತ್ತದೆ",
            "mr": f"खरेदी सुरक्षित आहे — नवीन EMI {emi_s}/महिना (एकूण {pct_s}) तुमच्या बजेटमध्ये बसतो",
        },
        "CAUTION": {
            "hi": f"थोड़ा टाइट रहेगा — EMI {emi_s}/माह से कुल EMI {pct_s} हो जाएगी, 1-2 महीने रुकना बेहतर है",
            "te": f"కొంచెం టైట్ అవుతుంది — EMI {emi_s}/నెలకు (మొత్తం {pct_s}), 1-2 నెలలు ఆగడం మంచిది",
            "ta": f"சற்று இறுக்கமாக இருக்கும் — EMI {emi_s}/மாதம் ({pct_s}), 1-2 மாதம் காத்திருப்பது நல்லது",
            "kn": f"ಸ್ವಲ್ಪ ಬಿಗಿಯಾಗುತ್ತದೆ — EMI {emi_s}/ತಿಂಗಳಿಗೆ ({pct_s}), 1-2 ತಿಂಗಳು ಕಾಯುವುದು ಉತ್ತಮ",
            "mr": f"थोडे ताण येईल — EMI {emi_s}/महिना ({pct_s}) होईल, 1-2 महिने थांबणे चांगले",
        },
        "HIGH_RISK": {
            "hi": f"अभी जोखिम भरा है — EMI {emi_s}/माह से कुल बोझ {pct_s} होगा और बचत खत्म हो सकती है",
            "te": f"ఇప్పుడు రిస్క్ ఎక్కువ — EMI {emi_s}/నెలకు అయితే మొత్తం భారం {pct_s} అవుతుంది",
            "ta": f"இப்போது ஆபத்தானது — EMI {emi_s}/மாதம் எடுத்தால் மொத்த சுமை {pct_s} ஆகும்",
            "kn": f"ಈಗ ಅಪಾಯಕಾರಿ — EMI {emi_s}/ತಿಂಗಳಿಗೆ ಆದರೆ ಒಟ್ಟು ಹೊರೆ {pct_s} ಆಗುತ್ತದೆ",
            "mr": f"सध्या धोकादायक आहे — EMI {emi_s}/महिना केल्यास एकूण भार {pct_s} होईल",
        },
    }

    emi_reason_map: dict[LanguageCode, tuple[str, str]] = {
        "hi": (f"कुल EMI भार: {tot_s}/माह ({pct_s})", f"आपातकालीन बचत: खरीद के बाद {buf_s} दिन का बैकअप (ब्याज: {int_s})"),
        "te": (f"మొత్తం EMI భారం: నెలకు {tot_s} (ఆదాయంలో {pct_s})", f"అత్యవసర బఫర్: కొనుగోలు తర్వాత {buf_s} రోజుల రక్షణ (వడ్డీ: {int_s})"),
        "ta": (f"மொத்த EMI சுமை: மாதம் {tot_s} ({pct_s})", f"அவசர பாதுகாப்பு: வாங்கிய பிறகு {buf_s} நாட்கள் (வட்டி: {int_s})"),
        "kn": (f"ಒಟ್ಟು EMI ಹೊರೆ: ತಿಂಗಳಿಗೆ {tot_s} ({pct_s})", f"ತುರ್ತು ಬಫರ್: ಖರೀದಿಯ ನಂತರ {buf_s} ದಿನಗಳು (ಬಡ್ಡಿ: {int_s})"),
        "mr": (f"एकूण EMI भार: {tot_s}/महिना ({pct_s})", f"आणीबाणीची बचत: खरेदीनंतर {buf_s} दिवस शिल्लक (व्याज: {int_s})"),
    }
    alt_map: dict[str, dict[LanguageCode, list[str]]] = {
        "SAFE": {
            "hi": ["यह खरीदारी बिना जरूरी खर्च दबाए आपके बजट में फिट बैठती है।"],
            "te": ["ఈ కొనుగోలు మీ నెలవారీ అవసరాలకు ఇబ్బంది లేకుండా సరిపోతుంది."],
            "ta": ["இந்த கொள்முதல் உங்கள் மாதாந்திர பட்ஜெட்டுக்குள் எளிதாக பொருந்துகிறது."],
            "kn": ["ಈ ಖರೀದಿ ನಿಮ್ಮ ತಿಂಗಳ ಅಗತ್ಯಗಳಿಗೆ ತೊಂದರೆಯಿಲ್ಲದೆ ಸರಿಹೊಂದುತ್ತದೆ."],
            "mr": ["ही खरेदी तुमच्या मासिक बजेटमध्ये आरामात बसते."],
        },
        "CAUTION": {
            "hi": ["1-2 महीने रुककर थोड़ा डाउन पेमेंट बढ़ाएं ताकि बचत सुरक्षित रहे।"],
            "te": ["1-2 నెలలు ఆగి డౌన్ పేమెంట్ పెంచితే మీ పొదుపు సురక్షితంగా ఉంటుంది."],
            "ta": ["1-2 மாதம் காத்திருந்து முன்பணம் அதிகரித்தால் சேமிப்பு பாதுகாப்பாக இருக்கும்."],
            "kn": ["1-2 ತಿಂಗಳು ಕಾದು ಡೌನ್ ಪೇಮೆಂಟ್ ಹೆಚ್ಚಿಸಿದರೆ ಉಳಿತಾಯ ಸುರಕ್ಷಿತವಾಗಿರುತ್ತದೆ."],
            "mr": ["1-2 महिने थांबून डाउन पेमेंट वाढवल्यास तुमची बचत सुरक्षित राहील."],
        },
        "HIGH_RISK": {
            "hi": ["EMI बोझ 35% से कम रखने के लिए डाउन पेमेंट बढ़ाएं या कम कीमत वाला विकल्प चुनें।"],
            "te": ["EMI భారం 35% లోపు ఉంచడానికి డౌన్ పేమెంట్ పెంచండి లేదా కొంత కాలం ఆగండి."],
            "ta": ["EMI சுமையை 35% க்கு கீழ் வைக்க முன்பணம் அதிகரிக்கவும் அல்லது காத்திருக்கவும்."],
            "kn": ["EMI ಹೊರೆಯನ್ನು 35% ಕ್ಕಿಂತ ಕಡಿಮೆ ಇಡಲು ಡೌನ್ ಪೇಮೆಂಟ್ ಹೆಚ್ಚಿಸಿ ಅಥವಾ ಕಾಯಿರಿ."],
            "mr": ["EMI भार 35% च्या आत ठेवण्यासाठी डाउन पेमेंट वाढवा किंवा काही महिने थांबा."],
        },
    }

    r_titles = emi_reason_map[lang]
    localized_reasons = [
        ReasonItem(
            title=r_titles[0],
            detail=r_titles[0],
            impact="positive" if res.emi_to_income_pct <= 35 else ("warning" if res.emi_to_income_pct <= 45 else "danger"),
        ),
        ReasonItem(
            title=r_titles[1],
            detail=r_titles[1],
            impact="positive" if res.buffer_days_after_purchase >= 10 else "danger",
        ),
    ]

    return res.model_copy(
        update={
            "verdict": verdicts[res.risk_level][lang],
            "reasons": localized_reasons,
            "smart_alternatives": alt_map[res.risk_level][lang],
        }
    )


def localize_understood_summary(
    intent: str,
    lang: LanguageCode,
    amount: float,
    category: str = "",
    tenure: int = 6,
) -> str:
    amt_s = _fmt_inr(amount)
    if lang == "en":
        if intent == "SCAM_CHECK":
            return f"Scam & link check ({amt_s})" if amount > 0 else "Scam & message safety check"
        if intent == "EMI_CHECK":
            return f"EMI affordability check for {amt_s} over {tenure} months"
        if intent == "LOG_EXPENSE":
            return f"Logged {amt_s} expense ({category})"
        if intent == "LOG_INCOME":
            return f"Added {amt_s} income"
        return "Checked today's money health"

    labels: dict[str, dict[LanguageCode, str]] = {
        "SCAM_CHECK": {
            "hi": "स्कैम और लिंक जांच",
            "te": "స్కామ్ మరియు లింక్ తనిఖీ",
            "ta": "மோசடி மற்றும் லிங்க் சோதனை",
            "kn": "ವಂಚನೆ ಮತ್ತು ಲಿಂಕ್ ಪರಿಶೀಲನೆ",
            "mr": "फसवणूक आणि लिंक तपासणी",
        },
        "EMI_CHECK": {
            "hi": f"{amt_s} ({tenure} माह EMI) जांच",
            "te": f"{amt_s} ({tenure} నెలల EMI) తనిఖీ",
            "ta": f"{amt_s} ({tenure} மாத EMI) சோதனை",
            "kn": f"{amt_s} ({tenure} ತಿಂಗಳ EMI) ಪರಿಶೀಲನೆ",
            "mr": f"{amt_s} ({tenure} महिने EMI) तपासणी",
        },
        "LOG_EXPENSE": {
            "hi": f"{amt_s} खर्च दर्ज",
            "te": f"{amt_s} ఖర్చు నమోదు",
            "ta": f"{amt_s} செலவு பதிவு",
            "kn": f"{amt_s} ಖರ್ಚು ದಾಖಲು",
            "mr": f"{amt_s} खर्च नोंद",
        },
        "LOG_INCOME": {
            "hi": f"{amt_s} आय जोड़ी गई",
            "te": f"{amt_s} ఆదాయం జోడింపు",
            "ta": f"{amt_s} வருமானம் சேர்ப்பு",
            "kn": f"{amt_s} ಆದಾಯ ಸೇರ್ಪಡೆ",
            "mr": f"{amt_s} उत्पन्न नोंद",
        },
        "HEALTH_CHECK": {
            "hi": "आज की धन सुरक्षा जांच",
            "te": "ఈరోజు డబ్బు ఆరోగ్య తనిఖీ",
            "ta": "இன்றைய பண நிலை சோதனை",
            "kn": "ಇಂದಿನ ಹಣದ ಆರೋಗ್ಯ ಪರಿಶೀಲನೆ",
            "mr": "आजची आर्थिक सुरक्षा तपासणी",
        },
    }
    return labels.get(intent, labels["HEALTH_CHECK"])[lang]


def localize_csv_scan(res: CsvScanResponse, lang: LanguageCode) -> CsvScanResponse:
    if lang == "en":
        return res

    headlines: dict[str, dict[LanguageCode, str]] = {
        "SAFE": {
            "hi": "स्टेटमेंट का खर्च संतुलित दिख रहा है",
            "te": "మీ స్టేట్‌మెంట్ ఖర్చులు సమతుల్యంగా ఉన్నాయి",
            "ta": "உங்கள் வங்கி அறிக்கை செலவுகள் சமநிலையாக உள்ளன",
            "kn": "ನಿಮ್ಮ ಸ್ಟೇಟ್‌ಮೆಂಟ್ ಖರ್ಚು ಸಮತೋಲನದಲ್ಲಿದೆ",
            "mr": "स्टेटमेंटमधील खर्च संतुलित दिसत आहे",
        },
        "CAUTION": {
            "hi": "स्टेटमेंट में महीने के अंत का दबाव दिख रहा है",
            "te": "నెల చివర్లో ఖర్చుల ఒత్తిడి కనిపిస్తోంది",
            "ta": "மாத இறுதி செலவு அழுத்தம் காணப்படுகிறது",
            "kn": "ತಿಂಗಳ ಕೊನೆಯಲ್ಲಿ ಖರ್ಚಿನ ಒತ್ತಡ ಕಾಣುತ್ತಿದೆ",
            "mr": "महिन्याच्या शेवटी खर्चाचा ताण दिसत आहे",
        },
        "HIGH_RISK": {
            "hi": "सावधान: स्टेटमेंट में अधिक खर्च और नकदी संकट दिख रहा है",
            "te": "హెచ్చరిక: స్టేట్‌మెంట్‌లో అధిక ఖర్చు మరియు డబ్బు ఇబ్బంది ఉంది",
            "ta": "எச்சரிக்கை: அறிக்கையில் அதிக செலவு மற்றும் பண நெருக்கடி உள்ளது",
            "kn": "ಎಚ್ಚರಿಕೆ: ಸ್ಟೇಟ್‌ಮೆಂಟ್‌ನಲ್ಲಿ ಹೆಚ್ಚಿನ ಖರ್ಚು ಮತ್ತು ಹಣದ ಒತ್ತಡವಿದೆ",
            "mr": "सावधान: स्टेटमेंटमध्ये जास्त खर्च आणि पैशांची तूट दिसत आहे",
        },
    }
    net_s = _fmt_inr(abs(res.net_cashflow_inr))
    summary_line: dict[LanguageCode, str] = {
        "hi": f"{res.valid_rows} सही लेन-देन में शुद्ध शेष {'+' if res.net_cashflow_inr >= 0 else '-'}{net_s} है (अमान्य/खराब पंक्तियाँ हटाई गईं: {res.quarantined_rows})।",
        "te": f"{res.valid_rows} సరైన లావాదేవీలలో నికర మిగులు {'+' if res.net_cashflow_inr >= 0 else '-'}{net_s} ఉంది (పక్కన పెట్టిన తప్పు వరుసలు: {res.quarantined_rows}).",
        "ta": f"{res.valid_rows} சரியான பரிவர்த்தனைகளில் நிகர மீதி {'+' if res.net_cashflow_inr >= 0 else '-'}{net_s} (தடுக்கப்பட்ட தவறான வரிகள்: {res.quarantined_rows}).",
        "kn": f"{res.valid_rows} ಸರಿಯಾದ ವಹಿವಾಟುಗಳಲ್ಲಿ ನಿವ್ವಳ ಉಳಿಕೆ {'+' if res.net_cashflow_inr >= 0 else '-'}{net_s} ಇದೆ (ತಡೆಹಿಡಿದ ತಪ್ಪು ಸಾಲುಗಳು: {res.quarantined_rows}).",
        "mr": f"{res.valid_rows} वैध व्यवहारांनंतर निव्वळ शिल्लक {'+' if res.net_cashflow_inr >= 0 else '-'}{net_s} आहे (बाजूला काढलेल्या चुकीच्या ओळी: {res.quarantined_rows}).",
    }
    return res.model_copy(
        update={
            "headline": headlines[res.risk_level][lang],
            "plain_insights": [summary_line[lang], *res.plain_insights],
        }
    )


def build_voice_reply(
    intent: str,
    lang: LanguageCode,
    amount: float,
    money_health: MoneyHealthResponse | None = None,
    scam_result: ScamCheckResponse | None = None,
    emi_result: EmiCheckResponse | None = None,
) -> str:
    """Create a short, natural spoken response in the user's selected language."""
    amt_s = _fmt_inr(amount)
    if intent == "LOG_EXPENSE" and money_health:
        templates: dict[LanguageCode, str] = {
            "en": f"Logged {amt_s} expense. {money_health.headline}. You have {money_health.cash_buffer_days:.0f} days of cash buffer.",
            "hi": f"{amt_s} का खर्च दर्ज कर लिया गया। {money_health.headline}। आपके पास {money_health.cash_buffer_days:.0f} दिन की बचत बाकी है।",
            "te": f"{amt_s} ఖర్చు నమోదు చేయబడింది. {money_health.headline}. మీ దగ్గర {money_health.cash_buffer_days:.0f} రోజుల బఫర్ ఉంది.",
            "ta": f"{amt_s} செலவு சேர்க்கப்பட்டது. {money_health.headline}. உங்களிடம் {money_health.cash_buffer_days:.0f} நாட்கள் சேமிப்பு உள்ளது.",
            "kn": f"{amt_s} ಖರ್ಚು ದಾಖಲಿಸಲಾಗಿದೆ. {money_health.headline}. ನಿಮ್ಮಲ್ಲಿ {money_health.cash_buffer_days:.0f} ದಿನಗಳ ಬಫರ್ ಇದೆ.",
            "mr": f"{amt_s} चा खर्च नोंदवला आहे. {money_health.headline}. तुमच्याकडे {money_health.cash_buffer_days:.0f} दिवसांचा आधार शिल्लक आहे.",
        }
        return templates[lang]

    if intent == "LOG_INCOME" and money_health:
        templates = {
            "en": f"Added {amt_s} income! {money_health.headline}. Cash buffer is now {money_health.cash_buffer_days:.0f} days.",
            "hi": f"{amt_s} की आय जोड़ दी गई! {money_health.headline}। अब आपके पास {money_health.cash_buffer_days:.0f} दिन का बैकअप है।",
            "te": f"{amt_s} ఆదాయం జోడించబడింది! {money_health.headline}. ఇప్పుడు {money_health.cash_buffer_days:.0f} రోజుల బఫర్ ఉంది.",
            "ta": f"{amt_s} வருமானம் சேர்க்கப்பட்டது! {money_health.headline}. இப்போது {money_health.cash_buffer_days:.0f} நாட்கள் சேமிப்பு உள்ளது.",
            "kn": f"{amt_s} ಆದಾಯ ಸೇರಿಸಲಾಗಿದೆ! {money_health.headline}. ಈಗ {money_health.cash_buffer_days:.0f} ದಿನಗಳ ಬಫರ್ ಇದೆ.",
            "mr": f"{amt_s} चे उत्पन्न जोडले आहे! {money_health.headline}. आता {money_health.cash_buffer_days:.0f} दिवसांचा आधार आहे.",
        }
        return templates[lang]

    if intent == "SCAM_CHECK" and scam_result:
        return scam_result.verdict

    if intent == "EMI_CHECK" and emi_result:
        return emi_result.verdict

    if money_health:
        return f"{money_health.headline}. {money_health.plain_summary}"

    return "Done."
