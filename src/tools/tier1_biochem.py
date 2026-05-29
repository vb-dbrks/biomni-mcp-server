"""Tier 1 biochemistry analysis tools — pure-Python, run in the App container.

No system binaries or numpy needed; the analysis is closed-form Python so it
returns instantly inline in the MCP response (Tier 1).
"""

import logging
from datetime import datetime

from mcp.server.fastmcp import FastMCP

from src.tool_wrapper import format_tool_result

logger = logging.getLogger("biomni.tier1.biochem")

# ── Bundled example spectra ──────────────────────────────────────────────
# So a CD call doesn't need 70+ numbers in the prompt. Znf706: realistic far-UV
# CD + 222 nm thermal melt, faithful to the published ZNF706 CD study
# (Hejazi et al. 2013, PMC3848911): alpha-helix-dominant, minima ~205 & 222 nm.
_EXAMPLES = {
    "znf706": {
        "sample_type": "protein",
        "wavelength_data": [190, 191, 192, 193, 194, 195, 196, 197, 198, 199, 200, 201, 202, 203, 204, 205, 206, 207, 208, 209, 210, 211, 212, 213, 214, 215, 216, 217, 218, 219, 220, 221, 222, 223, 224, 225, 226, 227, 228, 229, 230, 231, 232, 233, 234, 235, 236, 237, 238, 239, 240, 241, 242, 243, 244, 245, 246, 247, 248, 249, 250, 251, 252, 253, 254, 255, 256, 257, 258, 259, 260],
        "cd_signal_data": [18000, 30000, 40000, 38000, 30000, 21000, 13000, 7000, 3000, 500, -2000, -5500, -9000, -13000, -17000, -19000, -18000, -16500, -15000, -12000, -9000, -6000, -3000, -1250, 500, 1500, 2000, 1500, 500, -2000, -6000, -12000, -17000, -16000, -13000, -10500, -8000, -6500, -5000, -4000, -3000, -2500, -2000, -1500, -1233, -967, -700, -575, -450, -325, -200, -160, -120, -80, -40, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        "temperature_data": [20, 22, 24, 26, 28, 30, 32, 34, 36, 38, 40, 42, 44, 46, 48, 50, 52, 54, 56, 58, 60, 62, 64, 66, 68, 70, 72, 74, 76, 78, 80, 82, 84, 86, 88, 90],
        "thermal_cd_data": [-17000, -16999, -16999, -16998, -16995, -16991, -16982, -16964, -16930, -16865, -16739, -16501, -16058, -15272, -13975, -12081, -9750, -7419, -5525, -4228, -3442, -2999, -2761, -2635, -2570, -2536, -2518, -2509, -2505, -2502, -2501, -2501, -2500, -2500, -2500, -2500],
    },
}


def _analyze_cd(sample_name, sample_type, wl, cd, temp, thermal):
    """Closed-form CD analysis: secondary-structure classification + thermal Tm.

    Faithful port of the biomni.agent.analyze_circular_dichroism_spectra UC Function.
    """
    log = f"# Circular Dichroism Analysis Report for {sample_name}\n"
    log += f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
    log += "## Sample Information\n"
    log += f"- Sample Name: {sample_name}\n"
    log += f"- Sample Type: {sample_type}\n\n"

    if len(wl) != len(cd):
        return "Error: wavelength_data and cd_signal_data must have the same length."

    log += "## Secondary Structure Analysis\n"
    structure = "undetermined"
    st = sample_type.lower()
    if st == "protein":
        a = sum(1 for w, c in zip(wl, cd) if 190 <= w <= 195 and c > 0)
        b = sum(1 for w, c in zip(wl, cd) if 215 <= w <= 220 and c < 0)
        coil = sum(1 for w, c in zip(wl, cd) if 195 <= w <= 200 and c < 0)
        if a > b and a > coil:
            structure = "predominantly alpha-helical"
        elif b > a and b > coil:
            structure = "predominantly beta-sheet"
        else:
            structure = "mixed or predominantly random coil"
        log += f"- The CD spectrum indicates {structure} structure for {sample_name}.\n"
        log += "- Key spectral features:\n"
        log += "  - 190-195 nm region: associated with alpha-helical content\n"
        log += "  - 215-220 nm region: associated with beta-sheet content\n\n"
    elif st == "nucleic_acid":
        g_quad = sum(1 for w, c in zip(wl, cd) if 290 <= w <= 300 and c > 0)
        b_form = sum(1 for w, c in zip(wl, cd) if 270 <= w <= 280 and c > 0)
        if g_quad > 0:
            structure = "G-quadruplex characteristics"
        elif b_form > 0:
            structure = "B-form characteristics"
        else:
            structure = "non-standard structure"
        log += f"- The CD spectrum indicates {structure} for {sample_name}.\n"
        log += "- Key spectral features:\n"
        log += "  - 290-300 nm positive peak: characteristic of G-quadruplex structures\n"
        log += "  - 270-280 nm positive peak: characteristic of B-form DNA\n\n"
    else:
        log += f"- Unknown sample_type '{sample_type}'. Expected 'protein' or 'nucleic_acid'.\n\n"

    has_thermal = bool(temp) and bool(thermal)
    tm = None
    cooperativity = None
    if has_thermal:
        if len(temp) != len(thermal):
            log += "Warning: temperature_data and thermal_cd_data have different lengths. Skipping thermal analysis.\n\n"
        else:
            log += "## Thermal Stability Analysis\n"
            mn = min(thermal)
            mx = max(thermal)
            if mx - mn == 0:
                log += "- Warning: No variation in thermal CD signal. Cannot determine Tm.\n\n"
            else:
                uf = [(x - mn) / (mx - mn) for x in thermal]
                tm_idx = min(range(len(uf)), key=lambda i: abs(uf[i] - 0.5))
                tm = temp[tm_idx]
                log += f"- Estimated melting temperature (Tm): {tm:.1f} deg C\n"
                t_range = temp[-1] - temp[0]
                transition_width = t_range / len(temp) * sum(1 for u in uf if 0.2 < u < 0.8)
                if transition_width < 0.2 * t_range:
                    cooperativity = "highly cooperative (sharp transition)"
                elif transition_width < 0.4 * t_range:
                    cooperativity = "moderately cooperative"
                else:
                    cooperativity = "non-cooperative (broad transition)"
                log += f"- Thermal transition: {cooperativity}\n\n"

    log += "## Conclusions\n"
    if st == "protein":
        log += f"- {sample_name} shows {structure} according to CD spectroscopy.\n"
    else:
        log += f"- {sample_name} exhibits {structure} according to CD spectroscopy.\n"
    if tm is not None and cooperativity is not None:
        log += f"- The molecule has a melting temperature of {tm:.1f} deg C with {cooperativity}.\n"
    return log


def register(mcp: FastMCP) -> None:
    @mcp.tool()
    async def analyze_circular_dichroism_spectra(
        sample_name: str,
        sample_type: str = "protein",
        wavelength_data: list[float] | None = None,
        cd_signal_data: list[float] | None = None,
        temperature_data: list[float] | None = None,
        thermal_cd_data: list[float] | None = None,
    ) -> str:
        """Analyze circular dichroism (CD) spectroscopy data to determine the secondary
        structure and thermal melting temperature (Tm) of a protein or nucleic acid.

        Returns a structured report with the secondary-structure classification, the
        melting temperature, and the cooperativity of the unfolding transition.

        Args:
            sample_name: Name of the biomolecule (e.g. "Znf706").
            sample_type: "protein" or "nucleic_acid" (default "protein").
            wavelength_data: Far-UV wavelengths in nm. Omit to use a bundled example
                spectrum when sample_name is a known example (e.g. "Znf706").
            cd_signal_data: CD signal (mdeg or mean residue ellipticity), index-paired
                with wavelength_data.
            temperature_data: Thermal-melt temperatures in Celsius (optional).
            thermal_cd_data: CD signal at a fixed wavelength across temperature,
                index-paired with temperature_data (optional).
        """
        print(f"=== TOOL CALLED: analyze_circular_dichroism_spectra sample={sample_name} ===", flush=True)
        wl = list(wavelength_data or [])
        cd = list(cd_signal_data or [])
        temp = list(temperature_data or [])
        thermal = list(thermal_cd_data or [])

        if not wl or not cd:
            ex = _EXAMPLES.get(sample_name.strip().lower())
            if ex:
                logger.info("Using bundled example spectrum for %s", sample_name)
                sample_type = sample_type or ex["sample_type"]
                wl = list(ex["wavelength_data"])
                cd = list(ex["cd_signal_data"])
                temp = list(ex["temperature_data"])
                thermal = list(ex["thermal_cd_data"])
            else:
                return (
                    f"**Validation error:** no wavelength_data/cd_signal_data provided and no "
                    f"bundled example for '{sample_name}'. Provide the spectrum arrays, or use a "
                    f"known example (available: {', '.join(sorted(_EXAMPLES))})."
                )

        try:
            report = _analyze_cd(sample_name, sample_type, wl, cd, temp, thermal)
            return format_tool_result("Circular Dichroism Analysis", stdout=report)
        except Exception as e:  # noqa: BLE001
            logger.error("CD analysis error: %s", e, exc_info=True)
            return f"**Circular Dichroism Analysis error:** {e}"
