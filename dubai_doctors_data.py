"""
Dubai / UAE demo seed data for SehaLink.
Fees are consultation estimates in AED (UAE Dirhams). Names are illustrative; hospitals are real Dubai facilities.
"""

# Each row: (full_name, specialty_id, bio, rating, experience_years, consultation_fee_aed, available_days, hospital)
DUBAI_DOCTOR_ROWS_BASE = [
    ("Dr. Ahmed Al Mansouri", 1, "Family medicine and chronic disease follow-up; practising in Dubai Healthcare City.", 4.8, 16, 220, "Mon,Tue,Wed,Thu,Fri", "Mediclinic City Hospital, Dubai"),
    ("Dr. Fatima Al Kaabi", 1, "Preventive health, travel medicine, and women's wellness consultations.", 4.7, 11, 240, "Mon,Tue,Wed,Thu,Sat", "American Hospital Dubai"),
    ("Dr. Rajesh Kumar", 1, "General practice with focus on diabetes and hypertension management.", 4.6, 9, 195, "Sun,Mon,Tue,Wed,Thu", "Aster Hospital, Mankhool"),
    ("Dr. Sarah Collins", 1, "UK-trained GP; acute illness, referrals, and coordinated specialist care.", 4.8, 14, 260, "Mon,Tue,Wed,Thu,Fri", "King's College Hospital Dubai"),
    ("Dr. Omar Haddad", 2, "Interventional cardiology, coronary disease, and post-MI rehabilitation.", 4.9, 19, 520, "Mon,Tue,Wed,Thu", "Saudi German Hospital Dubai"),
    ("Dr. Layla Ibrahim", 2, "Heart failure, echocardiography, and women's cardiovascular risk.", 4.8, 12, 480, "Mon,Wed,Thu,Fri,Sat", "Burjeel Hospital for Advanced Surgery, Dubai"),
    ("Dr. James Chen", 2, "Arrhythmia management and preventive cardiology for busy professionals.", 4.9, 17, 550, "Tue,Wed,Thu,Fri,Sun", "NMC Royal Hospital, Dubai"),
    ("Dr. Priya Nair", 2, "Preventive cardiology and lipid disorders; multilingual clinic.", 4.7, 10, 450, "Mon,Tue,Thu,Fri", "Mediclinic Welcare Hospital, Dubai"),
    ("Dr. Mariam Al Suwaidi", 3, "Acne, eczema, psoriasis, and patch testing for allergies.", 4.7, 8, 380, "Mon,Tue,Wed,Thu,Fri", "Al Zahra Hospital Dubai"),
    ("Dr. Luca Romano", 3, "Skin cancer screening, mole mapping, and surgical dermatology.", 4.8, 15, 420, "Tue,Wed,Thu,Fri,Sat", "Canadian Specialist Hospital, Dubai"),
    ("Dr. Hana Al Shamsi", 3, "Cosmetic dermatology, laser, and scar revision.", 4.6, 7, 360, "Sun,Mon,Wed,Fri,Sat", "Emirates Hospital, Jumeirah"),
    ("Dr. Vikram Singh", 3, "Pediatric dermatology and adolescent skin care.", 4.7, 9, 340, "Mon,Tue,Wed,Thu", "Prime Medical Center, Sheikh Zayed Road"),
    ("Dr. Sophie Laurent", 4, "Migraine, epilepsy, and stroke risk reduction programmes.", 4.8, 13, 460, "Mon,Tue,Wed,Thu,Fri", "Mediclinic City Hospital, Dubai"),
    ("Dr. Khalid Al Rashid", 4, "Multiple sclerosis and neuroimmunology; MDT coordination.", 4.7, 11, 490, "Tue,Wed,Thu,Fri", "American Hospital Dubai"),
    ("Dr. Emily Clarke", 5, "Well-child visits, vaccines, and developmental checks.", 4.9, 10, 280, "Mon,Tue,Wed,Thu,Fri", "King's College Hospital Dubai"),
    ("Dr. Amara Diallo", 5, "Asthma, allergies, and nutrition for children and teens.", 4.8, 8, 270, "Mon,Wed,Thu,Fri,Sat", "Saudi German Hospital Dubai"),
    ("Dr. Ben Hartley", 5, "Newborn care, feeding issues, and NICU follow-up.", 4.7, 13, 300, "Tue,Thu,Fri,Sat", "Aster Hospital, Mankhool"),
    ("Dr. Youssef Al Mazrouei", 5, "Pediatric orthopedics referrals and sports clearance.", 4.8, 9, 290, "Sun,Mon,Tue,Wed,Thu", "NMC Royal Hospital, Dubai"),
    ("Dr. Elena Popescu", 6, "Hip and knee replacement and revision surgery planning.", 4.8, 18, 440, "Mon,Tue,Wed,Thu", "Burjeel Hospital for Advanced Surgery, Dubai"),
    ("Dr. Khalid Mansour", 6, "Sports injuries, ACL reconstruction, and fracture care.", 4.7, 14, 400, "Tue,Wed,Thu,Fri,Sat", "Mediclinic City Hospital, Dubai"),
    ("Dr. Tariq Al Farsi", 7, "Cataract assessment, glaucoma, and retinal disease.", 4.8, 14, 360, "Mon,Tue,Wed,Thu,Fri", "Iranian Hospital Dubai"),
    ("Dr. Nora Stevenson", 7, "Comprehensive eye exams and contact lens fitting.", 4.6, 9, 320, "Mon,Wed,Fri,Sat", "Zulekha Hospital Dubai"),
    ("Dr. Aisha Al Blooshi", 8, "Prenatal care, high-risk pregnancy coordination, and delivery planning.", 4.9, 12, 380, "Mon,Tue,Wed,Thu,Fri", "Al Zahra Hospital Dubai"),
    ("Dr. Claire Dubois", 8, "PCOS, endometriosis, and minimally invasive gynecology.", 4.7, 9, 370, "Tue,Wed,Thu,Fri", "American Hospital Dubai"),
    ("Dr. Daniel Brooks", 9, "Anxiety, depression, and medication management with therapy liaison.", 4.8, 13, 420, "Mon,Tue,Wed,Thu", "King's College Hospital Dubai"),
    ("Dr. Mia Johansson", 9, "CBT-oriented psychiatry and mood disorders in adults.", 4.7, 8, 400, "Wed,Thu,Fri,Sat", "Emirates Hospital, Jumeirah"),
    ("Dr. Yusuf Al Amin", 10, "General and cosmetic dentistry, implants, and pain-free techniques.", 4.7, 7, 250, "Mon,Tue,Wed,Thu,Fri,Sat", "Prime Medical Center, Sheikh Zayed Road"),
    ("Dr. Rachel Kim", 10, "Orthodontics, Invisalign, and bite correction for teens and adults.", 4.8, 10, 320, "Tue,Wed,Thu,Fri", "Mediclinic Welcare Hospital, Dubai"),
    ("Dr. Hana Petrov", 11, "Chronic sinusitis, hearing loss, and pediatric ENT.", 4.6, 10, 310, "Mon,Tue,Wed,Thu", "Saudi German Hospital Dubai"),
    ("Dr. Samuel Osei", 11, "Sleep apnea surgery and nasal airway procedures.", 4.7, 12, 340, "Mon,Wed,Thu,Fri", "Canadian Specialist Hospital, Dubai"),
    ("Dr. Marcus Webb", 12, "Type 1 and 2 diabetes, insulin pumps, and thyroid disorders.", 4.8, 16, 410, "Mon,Tue,Wed,Thu,Fri", "NMC Royal Hospital, Dubai"),
    ("Dr. Leila Ahmadi", 12, "Obesity medicine, adrenal disorders, and metabolic health.", 4.7, 11, 390, "Tue,Wed,Thu,Fri,Sat", "Aster Hospital, Mankhool"),
    ("Dr. Hassan Al Turki", 13, "Kidney stones, BPH, and minimally invasive urology.", 4.7, 14, 400, "Mon,Tue,Thu,Fri", "Burjeel Hospital for Advanced Surgery, Dubai"),
    ("Dr. Ivan Petrov", 13, "Male infertility evaluation and urologic oncology referrals.", 4.6, 10, 380, "Wed,Thu,Fri,Sun", "American Hospital Dubai"),
    ("Dr. Mei Lin", 14, "IBD, liver disease, and advanced endoscopy pathways.", 4.8, 12, 430, "Mon,Tue,Wed,Thu", "Mediclinic City Hospital, Dubai"),
    ("Dr. Andre Martin", 14, "GERD, hepatitis B/C care, and colon cancer screening.", 4.7, 9, 400, "Tue,Wed,Thu,Fri", "King's College Hospital Dubai"),
    ("Dr. Fatou Diop", 15, "Asthma, COPD, and pulmonary rehabilitation.", 4.7, 11, 370, "Mon,Tue,Wed,Thu,Fri", "Zulekha Hospital Dubai"),
    ("Dr. George Papadakis", 15, "Lung nodules, bronchoscopy, and sleep-disordered breathing.", 4.8, 15, 410, "Mon,Wed,Thu,Fri", "Saudi German Hospital Dubai"),
    ("Dr. Ingrid Holm", 16, "Rheumatoid arthritis, lupus, and biologic therapy monitoring.", 4.8, 13, 400, "Tue,Wed,Thu,Fri", "Al Zahra Hospital Dubai"),
    ("Dr. Victor Okafor", 17, "Solid tumour oncology and multidisciplinary tumour boards.", 4.9, 20, 550, "Mon,Tue,Wed,Thu", "NMC Royal Hospital, Dubai"),
    ("Dr. Nina Schulz", 17, "Hematologic malignancies and chemotherapy planning.", 4.8, 16, 530, "Mon,Tue,Thu,Fri", "American Hospital Dubai"),
    ("Dr. Rania Khalil", 18, "CKD, dialysis planning, and resistant hypertension.", 4.7, 12, 420, "Mon,Tue,Wed,Thu,Fri", "Mediclinic Welcare Hospital, Dubai"),
    ("Dr. Kofi Mensah", 19, "Anemia, clotting disorders, and benign hematology.", 4.8, 14, 440, "Tue,Wed,Thu,Fri", "King's College Hospital Dubai"),
    ("Dr. Yuki Tanaka", 20, "MRI and CT reporting; interventional radiology referrals.", 4.7, 11, 350, "Mon,Tue,Wed,Thu", "Canadian Specialist Hospital, Dubai"),
    ("Dr. Noora Al Falasi", 1, "Occupational health, visa medicals, and lifestyle medicine.", 4.5, 6, 210, "Sun,Mon,Tue,Wed,Thu", "Emirates Hospital, Jumeirah"),
    ("Dr. Ibrahim Al Hashimi", 6, "Spine surgery assessment and second opinions for complex cases.", 4.9, 21, 480, "Mon,Tue,Wed", "Burjeel Hospital for Advanced Surgery, Dubai"),
    ("Dr. Saeed Al Nuaimi", 1, "Long-term follow-up after hospital discharge; home visit coordination where available.", 4.6, 12, 230, "Mon,Tue,Wed,Thu,Fri", "Thumbay Hospital, Dubai"),
    ("Dr. Christina Volkov", 1, "Travel vaccines, occupational screening, and expatriate health checks.", 4.7, 10, 245, "Tue,Wed,Thu,Fri,Sat", "Medcare Hospital, Al Safa"),
    ("Dr. Hamad Al Ketbi", 2, "Structural heart disease, TAVR pathways, and valve clinic assessments.", 4.9, 22, 580, "Mon,Tue,Wed,Thu", "Burjeel Medical City, Dubai"),
    ("Dr. Ananya Desai", 2, "Women's heart health post-pregnancy and lipid clinic.", 4.8, 11, 470, "Wed,Thu,Fri,Sat", "Aster Hospital, Mankhool"),
    ("Dr. Mohammed Al Zaabi", 3, "Hair loss, alopecia areata, and scalp disorders.", 4.6, 8, 350, "Mon,Tue,Thu,Fri", "Mediclinic Parkview Hospital, Dubai"),
    ("Dr. Isabel Costa", 4, "Movement disorders, Parkinson's care, and botulinum therapy referrals.", 4.8, 16, 510, "Mon,Tue,Wed,Thu", "King's College Hospital Dubai"),
    ("Dr. Zainab El-Sayed", 5, "Adolescent medicine, mental health screening, and school health.", 4.7, 9, 275, "Sun,Mon,Tue,Wed,Thu", "Latifa Hospital, Dubai"),
    ("Dr. Thomas Wright", 6, "Shoulder arthroscopy, rotator cuff, and upper limb trauma.", 4.7, 15, 415, "Tue,Wed,Thu,Fri", "Saudi German Hospital Dubai"),
    ("Dr. Arjun Mehta", 7, "Pediatric ophthalmology and strabismus assessment.", 4.8, 10, 330, "Mon,Tue,Wed,Thu,Fri", "Al Jalila Children's Specialty Hospital, Dubai"),
    ("Dr. Latifa Al Hammadi", 8, "Fertility counselling and recurrent pregnancy loss pathways.", 4.8, 13, 395, "Mon,Tue,Wed,Thu", "IVI Middle East Fertility Clinic, Dubai"),
    ("Dr. Oliver Grant", 9, "ADHD assessment in adults, sleep psychiatry, and work-stress burnout.", 4.7, 12, 435, "Mon,Wed,Thu,Fri", "The LightHouse Arabia, Dubai"),
    ("Dr. Karim Nassar", 10, "Endodontics, root canal retreatment, and dental trauma.", 4.8, 9, 290, "Tue,Wed,Thu,Fri,Sat", "Dental Studio, Dubai Marina"),
    ("Dr. Sunita Rao", 11, "Voice disorders, professional singers' clinic, and laryngology.", 4.7, 11, 325, "Mon,Tue,Wed,Thu", "American Hospital Dubai"),
    ("Dr. Faisal Al Dhaheri", 12, "Thyroid nodules, fine-needle aspiration coordination, and parathyroid care.", 4.8, 14, 405, "Mon,Tue,Wed,Thu,Fri", "Mediclinic City Hospital, Dubai"),
    ("Dr. Gregor Fischer", 13, "Overactive bladder, pelvic floor urology, and male incontinence.", 4.6, 12, 385, "Wed,Thu,Fri,Sat", "German Medical Center, Dubai"),
    ("Dr. Noura Al Sabah", 14, "Functional gut disorders, IBS, and nutrition-linked symptoms.", 4.7, 8, 365, "Mon,Tue,Wed,Thu,Fri", "King's College Hospital Dubai"),
    ("Dr. Patrick O'Brien", 15, "Interstitial lung disease and post-COVID respiratory clinics.", 4.8, 13, 395, "Tue,Wed,Thu,Fri", "NMC Royal Hospital, Dubai"),
    ("Dr. Amina Belkacem", 16, "Sjögren's, vasculitis, and pregnancy planning with autoimmune disease.", 4.7, 10, 415, "Mon,Wed,Thu,Fri", "Mediclinic Welcare Hospital, Dubai"),
    ("Dr. Stefan Mueller", 17, "Breast oncology and oncoplastic surgery referrals.", 4.9, 18, 540, "Mon,Tue,Wed,Thu", "Burjeel Cancer Institute, Dubai"),
    ("Dr. Hisham Al Awadhi", 18, "Transplant evaluation support and electrolyte disorders.", 4.8, 15, 445, "Tue,Wed,Thu,Fri", "American Hospital Dubai"),
    ("Dr. Margaret Oduya", 19, "Thalassemia care, iron overload, and transfusion medicine liaison.", 4.7, 11, 425, "Mon,Tue,Wed,Thu", "Dubai Hospital"),
    ("Dr. David Okonkwo", 20, "Musculoskeletal ultrasound reporting and image-guided injections.", 4.6, 9, 340, "Mon,Tue,Wed,Thu,Fri", "Prime Hospital, Garhoud"),
]

_HOSPITALS = (
    "Mediclinic City Hospital, Dubai",
    "American Hospital Dubai",
    "King's College Hospital Dubai",
    "Saudi German Hospital Dubai",
    "Burjeel Hospital for Advanced Surgery, Dubai",
    "Burjeel Medical City, Dubai",
    "NMC Royal Hospital, Dubai",
    "Aster Hospital, Mankhool",
    "Mediclinic Welcare Hospital, Dubai",
    "Al Zahra Hospital Dubai",
    "Canadian Specialist Hospital, Dubai",
    "Emirates Hospital, Jumeirah",
    "Zulekha Hospital Dubai",
    "Iranian Hospital Dubai",
    "Prime Medical Center, Sheikh Zayed Road",
    "Thumbay Hospital, Dubai",
    "Medcare Hospital, Al Safa",
    "Mediclinic Parkview Hospital, Dubai",
    "Rashid Hospital, Dubai",
    "Dubai Hospital",
    "Latifa Hospital, Dubai",
    "Al Jalila Children's Specialty Hospital, Dubai",
    "Prime Hospital, Garhoud",
    "Fakeeh University Hospital, Dubai",
    "Aster Clinic, Dubai",
    "NMC Specialty Hospital, Al Nahda",
)

_DAYS = (
    "Mon,Tue,Wed,Thu,Fri",
    "Mon,Tue,Wed,Thu,Sat",
    "Sun,Mon,Tue,Wed,Thu",
    "Tue,Wed,Thu,Fri,Sat",
    "Mon,Wed,Thu,Fri,Sun",
    "Mon,Tue,Thu,Fri",
    "Wed,Thu,Fri,Sat",
)

# Hand-crafted short bios per specialty (rotated for generated rows)
_SPEC_BIOS: dict[int, tuple[str, ...]] = {
    1: (
        "General practice — acute illness, chronic follow-up, and coordinated referrals.",
        "GP-led preventive care, health screening, and medication reviews.",
        "Family medicine clinic; women's and men's health check-ups.",
        "Primary care for busy professionals; same-week acute slots when available.",
        "Long-term hypertension and diabetes care with lifestyle coaching.",
    ),
    2: (
        "Cardiology — ischemic heart disease, angina assessment, and risk stratification.",
        "Heart failure clinic; device checks and medication optimisation.",
        "Preventive cardiology, stress testing pathways, and lipid management.",
        "Sports cardiology screening and palpitation evaluation.",
        "Post-cardiac surgery follow-up and rehabilitation liaison.",
    ),
    3: (
        "Dermatology — inflammatory skin disease and patch testing.",
        "Acne and rosacea programmes; medical and procedural options.",
        "Skin cancer surveillance and surgical dermatology referrals.",
        "Hair and nail disorders; trichology-oriented assessment.",
        "Pediatric eczema and contact dermatitis management.",
    ),
    4: (
        "Neurology — headache disorders and migraine care plans.",
        "Epilepsy monitoring, medication adjustment, and safety counselling.",
        "Peripheral neuropathy and radiculopathy assessment.",
        "Memory clinic referrals and cognitive screening coordination.",
        "Movement disorder evaluation and multidisciplinary support.",
    ),
    5: (
        "Pediatrics — growth, feeding, and developmental surveillance.",
        "Asthma and wheeze action plans for children and adolescents.",
        "Vaccination schedules, travel vaccines, and school health forms.",
        "Common infections, fever, and urgent paediatric review.",
        "Adolescent health, sports clearance, and mental wellness screening.",
    ),
    6: (
        "Orthopedics — knee and hip arthritis; injection and surgical pathways.",
        "Sports medicine; ligament injuries and return-to-play planning.",
        "Foot and ankle disorders; gait-related pain assessment.",
        "Spine-related pain and sciatica evaluation.",
        "Fracture care, cast management, and trauma follow-up.",
    ),
    7: (
        "Ophthalmology — cataract pathways and pre-operative assessment.",
        "Glaucoma screening, IOP monitoring, and visual field testing.",
        "Diabetic eye disease screening and retinal referrals.",
        "Dry eye, blepharitis, and ocular surface disease.",
        "Refractive surgery counselling and contact lens complications.",
    ),
    8: (
        "Gynecology — routine well-woman checks and contraception counselling.",
        "Menstrual disorders, fibroids, and minimally invasive options.",
        "Prenatal visits and delivery planning with hospital partners.",
        "PCOS, fertility work-up coordination, and hormone balance.",
        "Menopause symptom management and bone health review.",
    ),
    9: (
        "Psychiatry — mood and anxiety disorders; medication and therapy liaison.",
        "Stress, burnout, and adjustment disorder support.",
        "Sleep-related mental health and circadian disruption.",
        "Medication reviews with focus on tolerability and adherence.",
        "Collaborative care with psychologists and community services.",
    ),
    10: (
        "Dentistry — preventive care, fillings, and oral hygiene programmes.",
        "Cosmetic dentistry, whitening, and smile assessment.",
        "Periodontal maintenance and gum disease management.",
        "Oral surgery referrals and wisdom tooth evaluation.",
        "Family dentistry for adults and teens.",
    ),
    11: (
        "ENT — sinonasal disease, allergy-related congestion, and sinus care.",
        "Hearing tests, tinnitus assessment, and hearing aid pathways.",
        "Throat infections, tonsillitis, and voice strain evaluation.",
        "Pediatric ENT; ear infections and adenoid issues.",
        "Balance disorders and vertigo assessment.",
    ),
    12: (
        "Endocrinology — diabetes technology, pumps, and CGM interpretation.",
        "Thyroid disorders, nodules, and hormone replacement titration.",
        "PCOS-related metabolic care and weight strategies.",
        "Adrenal and pituitary disorder follow-up.",
        "Osteoporosis and calcium metabolism review.",
    ),
    13: (
        "Urology — urinary tract infections, prostatitis, and recurrent UTI work-up.",
        "Kidney stone prevention, metabolic evaluation, and lithotripsy liaison.",
        "BPH medical management and surgical options discussion.",
        "Male infertility semen analysis coordination.",
        "Bladder symptoms and incontinence assessment.",
    ),
    14: (
        "Gastroenterology — reflux, dyspepsia, and H. pylori pathways.",
        "IBS and functional bowel disorder care plans.",
        "Inflammatory bowel disease monitoring and infusion liaison.",
        "Liver enzyme abnormalities and hepatitis screening.",
        "Colon cancer screening and polyp surveillance coordination.",
    ),
    15: (
        "Pulmonology — asthma and allergic airway disease.",
        "COPD optimisation, inhaler technique, and exacerbation prevention.",
        "Chronic cough, bronchitis, and post-viral breathlessness.",
        "Sleep apnoea screening and CPAP liaison.",
        "Occupational lung disease and exposure history review.",
    ),
    16: (
        "Rheumatology — joint pain, inflammatory arthritis, and early referral.",
        "Connective tissue disease monitoring and lab interpretation.",
        "Osteoporosis and fracture risk assessment.",
        "Fibromyalgia and chronic pain multidisciplinary planning.",
        "Gout, pseudogout, and crystal arthritis management.",
    ),
    17: (
        "Oncology — new diagnosis counselling and staging pathway coordination.",
        "Chemotherapy side-effect support and survivorship planning.",
        "Tumour marker interpretation with multidisciplinary team input.",
        "Palliative symptom liaison and pain team referrals.",
        "Genetic risk discussion and high-risk screening programmes.",
    ),
    18: (
        "Nephrology — chronic kidney disease staging and renoprotection.",
        "Hypertension secondary to renal causes.",
        "Electrolyte disorders and acid-base balance review.",
        "Dialysis modality education and vascular access planning.",
        "Proteinuria and glomerular disease work-up.",
    ),
    19: (
        "Hematology — anaemia classification, iron studies, and B12/folate review.",
        "Thrombosis risk, anticoagulation liaison, and bleeding disorders.",
        "Blood count abnormalities and bone marrow referral pathways.",
        "Sickle cell and thalassaemia clinic support.",
        "Pre-operative haematology optimisation.",
    ),
    20: (
        "Radiology — imaging appropriateness advice and report correlation.",
        "Musculoskeletal MRI and ultrasound result review with referrers.",
        "CT and contrast safety screening coordination.",
        "Breast imaging pathways and second-read discussion.",
        "Interventional radiology referral for drainage and biopsy procedures.",
    ),
}

_GIVEN = (
    "Ali", "Hind", "Sultan", "Reem", "Khalil", "Maha", "Tariq", "Lina", "Fadi", "Hessa",
    "Nasser", "Dana", "Walid", "Salma", "Rami", "Yasmin", "Ziad", "Nadia", "Karim", "Rasha",
    "Samir", "Amal", "Hadi", "Farah", "Jad", "Maya", "Omar", "Leila", "Bassam", "Hala",
    "Tamer", "Rita", "Wissam", "Joelle", "Marwan", "Elise", "Adnan", "Celine", "Ghassan", "Nour",
)

_FAMILY = (
    "Al Nahyan", "Al Suwaidi", "Al Shamsi", "Al Mazrouei", "Al Ketbi", "Al Nuaimi", "Al Zaabi",
    "Al Mansouri", "Al Kaabi", "Al Rashid", "Al Farsi", "Al Blooshi", "Al Turki", "Al Falasi",
    "Al Hashimi", "Al Dhaheri", "Al Awadhi", "Al Sabah", "Al Hammadi", "Al Amin",
    "Kumar", "Singh", "Nair", "Desai", "Mehta", "Rao", "Iyer", "Reddy", "Kapoor", "Malhotra",
    "Haddad", "Mansour", "Khalil", "Nasr", "Fakhoury", "Saad", "Harb", "Awad", "Sabbagh", "Diab",
    "Okafor", "Mensah", "Okonkwo", "Diallo", "Ndiaye", "Kone", "Traore", "Osei", "Adeyemi", "Bello",
    "Petrov", "Volkov", "Popescu", "Novak", "Kowalski", "Schmidt", "Weber", "Fischer", "Mueller", "Braun",
    "Chen", "Tanaka", "Kim", "Park", "Nguyen", "Wong", "Lau", "Lim", "Ho", "Chua",
    "Brooks", "Wright", "Collins", "Stevenson", "O'Brien", "Grant", "Clarke", "Hartley", "Webb", "Martin",
    "Romano", "Costa", "Laurent", "Dubois", "Johansson", "Holm", "Schulz", "Papadakis", "Volkov", "Fischer",
)

# Base consultation fee (AED) per specialty id; small jitter added per row
_BASE_FEE = {
    1: 210, 2: 480, 3: 360, 4: 450, 5: 275, 6: 395, 7: 330, 8: 375, 9: 410, 10: 265,
    11: 315, 12: 395, 13: 385, 14: 395, 15: 375, 16: 400, 17: 520, 18: 425, 19: 430, 20: 335,
}


def _generated_doctor_rows(target_total: int = 158) -> list[tuple]:
    """Synthetic but plausible roster rows so the demo exceeds 150 doctors total."""
    need = max(0, target_total - len(DUBAI_DOCTOR_ROWS_BASE))
    out: list[tuple] = []
    for i in range(need):
        spec_id = (i % 20) + 1
        given = _GIVEN[i % len(_GIVEN)]
        family = _FAMILY[(i * 7 + spec_id) % len(_FAMILY)]
        name = f"Dr. {given} {family}"
        bios = _SPEC_BIOS[spec_id]
        bio = bios[i % len(bios)]
        rating = round(4.5 + ((i + spec_id) % 5) * 0.1, 1)
        exp = 6 + ((i + spec_id * 3) % 16)
        fee = min(650, max(180, _BASE_FEE[spec_id] + ((i * 13) % 9) * 10 - 20))
        days = _DAYS[i % len(_DAYS)]
        hospital = _HOSPITALS[(i + spec_id * 11) % len(_HOSPITALS)]
        out.append((name, spec_id, bio, rating, exp, fee, days, hospital))
    return out


DUBAI_DOCTOR_ROWS = list(DUBAI_DOCTOR_ROWS_BASE) + _generated_doctor_rows(158)

if len(DUBAI_DOCTOR_ROWS) <= 150:  # sanity check for demo roster size
    raise RuntimeError("SehaLink seed: expected more than 150 doctors in DUBAI_DOCTOR_ROWS.")
