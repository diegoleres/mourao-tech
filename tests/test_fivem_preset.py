import unittest
import xml.etree.ElementTree as ET

from mourao_tech import fivem_preset

SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>

<Settings>
  <version value="27" />
  <configSource>SMC_AUTO</configSource>
  <graphics>
    <Tessellation value="3" />
    <LodScale value="0.500000" />
    <PedLodBias value="0.200000" />
    <VehicleLodBias value="0.000000" />
    <ShadowQuality value="2" />
    <ReflectionQuality value="1" />
    <ReflectionMSAA value="4" />
    <SSAO value="2" />
    <AnisotropicFiltering value="16" />
    <MSAA value="0" />
    <MSAAFragments value="0" />
    <MSAAQuality value="0" />
    <SamplingMode value="0" />
    <TextureQuality value="1" />
    <ParticleQuality value="1" />
    <WaterQuality value="1" />
    <GrassQuality value="1" />
    <ShaderQuality value="1" />
    <Shadow_SoftShadows value="5" />
    <UltraShadows_Enabled value="false" />
    <Shadow_ParticleShadows value="true" />
    <Shadow_Distance value="1.000000" />
    <Shadow_LongShadows value="false" />
    <Shadow_SplitZStart value="0.930000" />
    <Shadow_SplitZEnd value="0.890000" />
    <Shadow_aircraftExpWeight value="0.990000" />
    <Shadow_DisableScreenSizeCheck value="false" />
    <Reflection_MipBlur value="true" />
    <FXAA_Enabled value="true" />
    <TXAA_Enabled value="false" />
    <Lighting_FogVolumes value="true" />
    <Shader_SSA value="true" />
    <DX_Version value="2" />
    <CityDensity value="0.500000" />
    <PedVarietyMultiplier value="0.500000" />
    <VehicleVarietyMultiplier value="0.500000" />
    <PostFX value="1" />
    <DoF value="false" />
    <HdStreamingInFlight value="false" />
    <MaxLodScale value="0.000000" />
    <MotionBlurStrength value="0.000000" />
    <CustomUnknownTag value="keepme" />
  </graphics>
  <system>
    <numReplayBlocks value="30" />
  </system>
  <audio>
    <Audio3d value="false" />
  </audio>
  <video>
    <AdapterIndex value="0" />
    <OutputIndex value="0" />
    <ScreenWidth value="1920" />
    <ScreenHeight value="1080" />
    <RefreshRate value="60" />
    <Windowed value="2" />
    <VSync value="0" />
    <Stereo value="0" />
    <Convergence value="0.100000" />
    <Separation value="1.000000" />
    <PauseOnFocusLoss value="1" />
    <AspectRatio value="0" />
  </video>
  <VideoCardDescription>NVIDIA GeForce RTX 3060</VideoCardDescription>
</Settings>
"""


class TestFiveMPreset(unittest.TestCase):
    def test_evaluate_original_is_not_optimized(self):
        ev = fivem_preset.evaluate(SAMPLE, refresh_rate=75)
        self.assertFalse(ev["optimized"])
        failing = {c["label"] for c in ev["checks"] if not c["ok"]}
        self.assertIn("Sombras", failing)
        self.assertIn("Reflexos", failing)
        self.assertIn("Oclusão de ambiente (SSAO)", failing)
        self.assertIn("PostFX", failing)
        self.assertIn("Tela cheia", failing)
        self.assertIn("Taxa de atualização", failing)

    def test_apply_equilibrado(self):
        new = fivem_preset.apply_preset(SAMPLE, "equilibrado", refresh_rate=75)
        v = fivem_preset.get_values(new)
        self.assertEqual(v["ShadowQuality"], "1")
        self.assertEqual(v["Shadow_SoftShadows"], "0")
        self.assertEqual(v["ReflectionQuality"], "0")
        self.assertEqual(v["ReflectionMSAA"], "0")
        self.assertEqual(v["SSAO"], "0")
        self.assertEqual(v["PostFX"], "0")
        self.assertEqual(v["Lighting_FogVolumes"], "false")
        self.assertEqual(v["CityDensity"], "0.300000")
        self.assertEqual(v["Windowed"], "0")
        self.assertEqual(v["RefreshRate"], "75")
        self.assertEqual(v["VSync"], "0")
        # preservados
        self.assertEqual(v["ScreenWidth"], "1920")
        self.assertEqual(v["ScreenHeight"], "1080")
        self.assertEqual(v["CustomUnknownTag"], "keepme")
        self.assertIn("NVIDIA GeForce RTX 3060", new)
        ET.fromstring(new)  # continua válido
        self.assertTrue(fivem_preset.evaluate(new, refresh_rate=75)["optimized"])

    def test_apply_without_refresh_keeps_value(self):
        new = fivem_preset.apply_preset(SAMPLE, "equilibrado", refresh_rate=None)
        v = fivem_preset.get_values(new)
        self.assertEqual(v["RefreshRate"], "60")
        self.assertEqual(v["Windowed"], "0")
        ev = fivem_preset.evaluate(new, refresh_rate=None)
        self.assertTrue(ev["optimized"])

    def test_maximo_profile(self):
        new = fivem_preset.apply_preset(SAMPLE, "maximo", refresh_rate=144)
        v = fivem_preset.get_values(new)
        self.assertEqual(v["ShadowQuality"], "0")
        self.assertEqual(v["CityDensity"], "0.100000")
        self.assertEqual(v["LodScale"], "0.300000")
        self.assertEqual(v["FXAA_Enabled"], "false")
        self.assertEqual(v["TextureQuality"], "0")
        self.assertEqual(v["RefreshRate"], "144")

    def test_invalid_profile(self):
        with self.assertRaises(ValueError):
            fivem_preset.apply_preset(SAMPLE, "inexistente")

    def test_describe_changes(self):
        lines = fivem_preset.describe_changes(SAMPLE, refresh_rate=75)
        self.assertTrue(any("Sombras" in l for l in lines))
        self.assertTrue(any("Tela cheia" in l for l in lines))
        self.assertEqual(fivem_preset.describe_changes(
            fivem_preset.apply_preset(SAMPLE, "equilibrado", refresh_rate=75), refresh_rate=75), [])


if __name__ == "__main__":
    unittest.main()
