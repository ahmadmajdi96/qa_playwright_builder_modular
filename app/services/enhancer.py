from dataclasses import dataclass
from typing import Any, Dict
import dspy

from app.sqa.dspy_signatures import ModuleMapSignature, EnhancedPromptSignature, RepairPromptSignature
from app.sqa.spec_constants import REQUIRED_SECTIONS_ENHANCED
from app.utils.validation import validate_enhanced_prompt

@dataclass
class EnhanceResult:
    module_map: str
    enhanced_prompt: str
    validation: Dict[str, Any]
    repairs_done: int

class TwoStageEnhancer:
    def __init__(self) -> None:
        self.stage1 = dspy.ChainOfThought(ModuleMapSignature)
        self.stage2 = dspy.ChainOfThought(EnhancedPromptSignature)
        self.repair = dspy.ChainOfThought(RepairPromptSignature)

    def run(self, details: str, max_repairs: int) -> EnhanceResult:
        mm = self.stage1(details=details)
        module_map = (mm.module_map or "").strip()

        out = self.stage2(details=details, module_map=module_map)
        enhanced = (out.enhanced_prompt or "").strip()

        v = validate_enhanced_prompt(enhanced, REQUIRED_SECTIONS_ENHANCED)
        repairs_done = 0
        while repairs_done < max_repairs and (not v["ok"] or v["warnings"]):
            out2 = self.repair(
                details=details,
                module_map=module_map,
                current_prompt=enhanced,
                missing_sections=", ".join(v["missing_sections"]),
                warnings=", ".join(v["warnings"]),
            )
            enhanced = (out2.repaired_prompt or "").strip()
            repairs_done += 1
            v = validate_enhanced_prompt(enhanced, REQUIRED_SECTIONS_ENHANCED)

        return EnhanceResult(module_map=module_map, enhanced_prompt=enhanced, validation=v, repairs_done=repairs_done)
