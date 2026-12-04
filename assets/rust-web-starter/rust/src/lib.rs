//! Rust 主体：状态管理、计算内核、DOM 渲染与事件绑定全部在此实现。
//! TypeScript 侧仅做 WASM 初始化（约 5 行薄壳）。

mod kernel;

use std::cell::RefCell;
use std::rc::Rc;

use wasm_bindgen::closure::Closure;
use wasm_bindgen::prelude::*;
use wasm_bindgen::JsCast;
use web_sys::HtmlButtonElement;

struct Inner {
    total: f64,
    runs: u32,
}

impl Inner {
    fn benchmark(&mut self, n: u32) -> f64 {
        let start = js_sys::Date::now();
        let mut data: Vec<f64> = (0..n as usize).map(|i| i as f64 * 0.5).collect();
        let checksum = kernel::axpy_batch(2.0, &mut data, 1.0);
        self.total += checksum;
        self.runs += 1;
        js_sys::Date::now() - start
    }

    fn render(&self) -> String {
        format!("完成 {} 次\n总校验和: {:.3}", self.runs, self.total)
    }
}

#[wasm_bindgen]
pub struct App {
    inner: Rc<RefCell<Inner>>,
}

#[wasm_bindgen]
impl App {
    #[wasm_bindgen(constructor)]
    pub fn new() -> App {
        console_error_panic_hook::set_once();
        App {
            inner: Rc::new(RefCell::new(Inner { total: 0.0, runs: 0 })),
        }
    }

    /// 在 Rust 中完成 DOM 查询、事件绑定与结果渲染。TS 薄壳只调用此方法。
    pub fn mount(&self) -> Result<(), JsValue> {
        let window = web_sys::window().ok_or_else(|| JsValue::from_str("no window"))?;
        let document = window
            .document()
            .ok_or_else(|| JsValue::from_str("no document"))?;

        let button = document
            .get_element_by_id("run")
            .ok_or_else(|| JsValue::from_str("missing #run"))?
            .dyn_into::<HtmlButtonElement>()?;

        let inner = self.inner.clone();
        let callback = Closure::wrap(Box::new(move || {
            let ms = inner.borrow_mut().benchmark(1_000_000);
            let text = inner.borrow().render();
            if let Some(doc) = web_sys::window().and_then(|w| w.document()) {
                if let Some(out) = doc.get_element_by_id("out") {
                    out.set_text_content(Some(&format!("{}\n耗时: {:.2} ms", text, ms)));
                }
            }
        }) as Box<dyn FnMut()>);

        button.set_onclick(Some(callback.as_ref().unchecked_ref()));
        callback.forget();
        Ok(())
    }

    pub fn run_benchmark(&mut self, n: u32) -> f64 {
        self.inner.borrow_mut().benchmark(n)
    }

    pub fn render(&self) -> String {
        self.inner.borrow().render()
    }
}

impl Default for App {
    fn default() -> Self {
        Self::new()
    }
}
