use wasm_bindgen::prelude::*;

/// Coarse-grained kernel: process an entire batch in one call to minimize
/// JS <-> WASM boundary crossings.
#[wasm_bindgen]
pub fn axpy_batch(a: f64, data: &mut [f64], b: f64) -> f64 {
    let mut checksum = 0.0;
    for value in data.iter_mut() {
        *value = a * *value + b;
        checksum += *value;
    }
    checksum
}

#[wasm_bindgen]
pub fn norm2(x: f64, y: f64) -> f64 {
    (x * x + y * y).sqrt()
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
}
