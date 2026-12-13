import type { LanguageCode } from "./types";

export interface UiStrings {
  tagline: string;
  tabs: {
    daily: string;
    money: string;
    scam: string;
    emi: string;
    csv: string;
    mlops: string;
  };
  voiceHeroTitle: string;
  voiceHeroSub: string;
  quickLogTitle: string;
}

const STRINGS: Record<LanguageCode, UiStrings> = {
  en: {
    tagline: "Everyday Money, Scam & EMI Safety Co-Pilot",
    tabs: {
      daily: "Daily Voice & 1-Tap",
      money: "Monthly Simulator",
      scam: "Scam & UPI Guard",
      emi: "Can I Afford This?",
      csv: "Statement Scanner",
      mlops: "AI & MLOps Health",
    },
    voiceHeroTitle: "Speak or Type Like WhatsApp",
    voiceHeroSub:
      "Pick your spoken language — FinShield listens, logs daily spend, checks scams/EMIs, and explains in your language",
    quickLogTitle: "1-Tap Daily Quick Log",
  },
  hi: {
    tagline: "रोज़मर्रा का पैसा, स्कैम और EMI सुरक्षा साथी",
    tabs: {
      daily: "वॉइस और 1-टैप",
      money: "मासिक बजट जांच",
      scam: "स्कैम और UPI सुरक्षा",
      emi: "क्या यह खरीद सकते हैं?",
      csv: "स्टेटमेंट स्कैनर",
      mlops: "AI और MLOps स्थिति",
    },
    voiceHeroTitle: "व्हाट्सऐप की तरह बोलें या लिखें",
    voiceHeroSub:
      "अपनी भाषा चुनें — FinShield आपकी बात सुनकर खर्च जोड़ेगा, स्कैम/EMI जांचेगा और आपकी भाषा में समझाएगा",
    quickLogTitle: "1-टैप दैनिक खर्च लॉग",
  },
  te: {
    tagline: "రోజువారీ డబ్బు, స్కామ్ & EMI రక్షణ సహాయకుడు",
    tabs: {
      daily: "వాయిస్ & 1-ట్యాప్",
      money: "నెలవారీ బడ్జెట్",
      scam: "స్కామ్ & UPI గార్డ్",
      emi: "కొనగలనా? (EMI)",
      csv: "స్టేట్‌మెంట్ స్కానర్",
      mlops: "AI & MLOps ఆరోగ్యం",
    },
    voiceHeroTitle: "వాట్సాప్‌లా మాట్లాడండి లేదా టైప్ చేయండి",
    voiceHeroSub:
      "మీ భాష ఎంచుకోండి — FinShield మీ మాట విని ఖర్చు రాస్తుంది, స్కామ్/EMI చెక్ చేసి మీ భాషలోనే చెబుతుంది",
    quickLogTitle: "1-ట్యాప్ రోజువారీ ఖర్చులు",
  },
  ta: {
    tagline: "தினசரி பணம், மோசடி & EMI பாதுகாப்பு துணை",
    tabs: {
      daily: "குரல் & 1-டேப்",
      money: "மாதாந்திர சிமுலேட்டர்",
      scam: "மோசடி & UPI காவல்",
      emi: "வாங்கலாமா? (EMI)",
      csv: "அறிக்கை ஸ்கேனர்",
      mlops: "AI & MLOps நிலை",
    },
    voiceHeroTitle: "வாட்ஸ்அப் போல பேசுங்கள் அல்லது தட்டச்சு செய்யுங்கள்",
    voiceHeroSub:
      "உங்கள் மொழியைத் தேர்ந்தெடுக்கவும் — FinShield கேட்டு செலவைப் பதிந்து உங்கள் மொழியிலேயே விளக்கும்",
    quickLogTitle: "1-டேப் தினசரி செலவு பதிவு",
  },
  kn: {
    tagline: "ದೈನಂದಿನ ಹಣ, ವಂಚನೆ & EMI ಸುರಕ್ಷತಾ ಸಹಾಯಕ",
    tabs: {
      daily: "ಧ್ವನಿ & 1-ಟ್ಯಾಪ್",
      money: "ತಿಂಗಳ ಬಜೆಟ್ ಪರೀಕ್ಷೆ",
      scam: "ವಂಚನೆ & UPI ರಕ್ಷಣೆ",
      emi: "ಖರೀದಿಸಬಹುದೇ? (EMI)",
      csv: "ಸ್ಟೇಟ್‌ಮೆಂಟ್ ಸ್ಕ್ಯಾನರ್",
      mlops: "AI & MLOps ಆರೋಗ್ಯ",
    },
    voiceHeroTitle: "ವಾಟ್ಸಾಪ್‌ನಂತೆ ಮಾತನಾಡಿ ಅಥವಾ ಟೈಪ್ ಮಾಡಿ",
    voiceHeroSub:
      "ನಿಮ್ಮ ಭಾಷೆಯನ್ನು ಆರಿಸಿ — FinShield ಕೇಳಿಸಿಕೊಂಡು ಖರ್ಚು ದಾಖಲಿಸಿ ನಿಮ್ಮ ಭಾಷೆಯಲ್ಲೇ ವಿವರಿಸುತ್ತದೆ",
    quickLogTitle: "1-ಟ್ಯಾಪ್ ದೈನಂದಿನ ಖರ್ಚು",
  },
  mr: {
    tagline: "दैनंदिन पैसा, फसवणूक आणि EMI सुरक्षा साथीदार",
    tabs: {
      daily: "व्हॉइस आणि 1-टॅप",
      money: "मासिक बजेट तपासणी",
      scam: "फसवणूक आणि UPI सुरक्षा",
      emi: "हे घेऊ शकतो का? (EMI)",
      csv: "स्टेटमेंट स्कॅनर",
      mlops: "AI आणि MLOps स्थिती",
    },
    voiceHeroTitle: "व्हॉट्सअॅपसारखे बोला किंवा टाइप करा",
    voiceHeroSub:
      "तुमची भाषा निवडा — FinShield तुमचे ऐकून खर्च नोंदवेल, स्कॅम/EMI तपासेल आणि तुमच्या भाषेत समजावेल",
    quickLogTitle: "1-टॅप दैनंदिन खर्च नोंद",
  },
};

export function getUiText(lang: LanguageCode): UiStrings {
  return STRINGS[lang] || STRINGS.en;
}
