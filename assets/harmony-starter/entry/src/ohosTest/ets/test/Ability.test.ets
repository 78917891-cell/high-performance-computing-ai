import { describe, expect, it } from '@ohos/hypium';
import nativeKernel from 'libentry.so';

export default function abilityTest() {
  describe('PerfHarmonyKernel', () => {
    it('axpy_linear_sequence_matches_hand_calculation', 0, () => {
      // 手算，n=3：i=0 → 2*0+1=1；i=1 → 2*0.5+1=2；i=2 → 2*1+1=3；合计 6
      expect(nativeKernel.axpyBenchmark(3)).assertEqual(6);
    });

    it('norm2_uses_pythagorean_triple', 0, () => {
      // 3-4-5 直角三角形
      expect(nativeKernel.norm2(3, 4)).assertEqual(5);
    });

    it('clamped_respects_upper_bound', 0, () => {
      expect(nativeKernel.clamped(9, 0, 5)).assertEqual(5);
    });

    it('clamped_respects_lower_bound', 0, () => {
      expect(nativeKernel.clamped(-1, 0, 5)).assertEqual(0);
    });
  });
}
