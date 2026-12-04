//! 纯 Rust 计算内核。批量处理，避免 JS <-> WASM 逐元素跨界。

/// y[i] = a * x[i] + b，返回校验和。
pub fn axpy_batch(a: f64, x: &mut [f64], b: f64) -> f64 {
    let mut checksum = 0.0;
    for value in x.iter_mut() {
        *value = a * *value + b;
        checksum += *value;
    }
    checksum
}

pub fn norm2(x: f64, y: f64) -> f64 {
    (x * x + y * y).sqrt()
}

pub fn clamped(value: f64, lo: f64, hi: f64) -> f64 {
    hi.min(lo.max(value))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn axpy_batch_computes_expected_values() {
        let mut data = [1.0, 2.0, 3.0];
        let checksum = axpy_batch(2.0, &mut data, 1.0);
        assert_eq!(data, [3.0, 5.0, 7.0]);
        assert_eq!(checksum, 15.0);
    }

    #[test]
    fn norm2_uses_pythagorean_triple() {
        assert_eq!(norm2(3.0, 4.0), 5.0);
    }

    #[test]
    fn clamped_respects_bounds() {
        assert_eq!(clamped(9.0, 0.0, 5.0), 5.0);
        assert_eq!(clamped(-1.0, 0.0, 5.0), 0.0);
        assert_eq!(clamped(3.0, 0.0, 5.0), 3.0);
    }
}
