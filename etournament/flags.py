"""Banderas de países a partir del código FIDE de tres letras."""
from __future__ import annotations

# código FIDE (3 letras) -> ISO 3166-1 alfa-2
_FED_ISO2 = {
    "AFG": "AF", "ALB": "AL", "ALG": "DZ", "AND": "AD", "ANG": "AO", "ARG": "AR", "ARM": "AM",
    "ARU": "AW", "AUS": "AU", "AUT": "AT", "AZE": "AZ", "BAH": "BS", "BAN": "BD", "BAR": "BB",
    "BLR": "BY", "BEL": "BE", "BIZ": "BZ", "BER": "BM", "BOL": "BO", "BIH": "BA", "BOT": "BW",
    "BRA": "BR", "BRN": "BH", "BUL": "BG", "BUR": "BF", "CAM": "KH", "CMR": "CM", "CAN": "CA",
    "CPV": "CV", "CAY": "KY", "CAF": "CF", "CHA": "TD", "CHI": "CL", "CHN": "CN", "COL": "CO",
    "COM": "KM", "CRC": "CR", "CRO": "HR", "CUB": "CU", "CYP": "CY", "CZE": "CZ", "DEN": "DK",
    "DJI": "DJ", "DMA": "DM", "DOM": "DO", "ECU": "EC", "EGY": "EG", "ESA": "SV", "ENG": "ENG",
    "EQG": "GQ", "EST": "EE", "ETH": "ET", "FRO": "FO", "FIJ": "FJ", "FIN": "FI", "FRA": "FR",
    "GAB": "GA", "GAM": "GM", "GEO": "GE", "GER": "DE", "GHA": "GH", "GRE": "GR", "GRN": "GD",
    "GUA": "GT", "GCI": "GG", "GUI": "GN", "GUY": "GY", "HAI": "HT", "HON": "HN", "HKG": "HK",
    "HUN": "HU", "ISL": "IS", "IND": "IN", "INA": "ID", "IRI": "IR", "IRQ": "IQ", "IRL": "IE",
    "ISR": "IL", "ISV": "VI", "ITA": "IT", "CIV": "CI", "JAM": "JM", "JPN": "JP", "JOR": "JO",
    "KAZ": "KZ", "KEN": "KE", "KGZ": "KG", "KOS": "XK", "KSA": "SA", "KUW": "KW", "LAO": "LA",
    "LAT": "LV", "LBN": "LB", "LBA": "LY", "LIE": "LI", "LTU": "LT", "LUX": "LU", "MAC": "MO",
    "MAD": "MG", "MAS": "MY", "MAW": "MW", "MDV": "MV", "MLI": "ML", "MLT": "MT", "MTN": "MR",
    "MRI": "MU", "MEX": "MX", "MDA": "MD", "MON": "MC", "MGL": "MN", "MNE": "ME", "MAR": "MA",
    "MOZ": "MZ", "MYA": "MM", "NAM": "NA", "NEP": "NP", "NED": "NL", "NZL": "NZ", "NCA": "NI",
    "NIG": "NE", "NGR": "NG", "NOR": "NO", "OMA": "OM", "PAK": "PK", "PAN": "PA", "PNG": "PG",
    "PAR": "PY", "PER": "PE", "PHI": "PH", "PLE": "PS", "POL": "PL", "POR": "PT", "PUR": "PR",
    "QAT": "QA", "ROU": "RO", "RUS": "RU", "RWA": "RW", "SMR": "SM", "SCO": "SCO", "SEN": "SN",
    "SRB": "RS", "SEY": "SC", "SLE": "SL", "SGP": "SG", "SVK": "SK", "SLO": "SI", "SOL": "SB",
    "SOM": "SO", "RSA": "ZA", "KOR": "KR", "SSD": "SS", "ESP": "ES", "SRI": "LK", "SUD": "SD",
    "SUI": "CH", "SUR": "SR", "SWE": "SE", "SYR": "SY", "TPE": "TW", "TJK": "TJ", "TAN": "TZ",
    "THA": "TH", "TLS": "TL", "TOG": "TG", "TTO": "TT", "TUN": "TN", "TUR": "TR", "TKM": "TM",
    "UGA": "UG", "UKR": "UA", "UAE": "AE", "USA": "US", "URU": "UY", "UZB": "UZ", "VAN": "VU",
    "VEN": "VE", "VIE": "VN", "WLS": "WLS", "YEM": "YE", "ZAM": "ZM", "ZIM": "ZW", "FID": "FID",
    "NIR": "GB", "GBR": "GB",
}

_TAG_FLAGS = {
    "ENG": "\U0001F3F4\U000E0067\U000E0062\U000E0065\U000E006E\U000E0067\U000E007F",
    "SCO": "\U0001F3F4\U000E0067\U000E0062\U000E0073\U000E0063\U000E0074\U000E007F",
    "WLS": "\U0001F3F4\U000E0067\U000E0062\U000E0077\U000E006C\U000E0073\U000E007F",
}


def _emoji_iso2(iso2: str) -> str:
    if len(iso2) != 2 or not iso2.isalpha():
        return ""
    return "".join(chr(0x1F1E6 + ord(ch) - ord("A")) for ch in iso2.upper())


_IMG_FIDE = ('<img class="bandera" src="/static/bandera-fide.svg" alt="FIDE" title="FIDE">')


def bandera(fed: str | None) -> str:
    """HTML de la bandera: emoji para países conocido, imagen oficial FIDE si no tiene federación."""
    code = (fed or "").strip().upper()
    if not code or code == "FID":
        return _IMG_FIDE
    if code in _TAG_FLAGS:
        return _TAG_FLAGS[code]
    iso2 = _FED_ISO2.get(code) or (code if len(code) == 2 else "")
    return _emoji_iso2(iso2) or _IMG_FIDE
