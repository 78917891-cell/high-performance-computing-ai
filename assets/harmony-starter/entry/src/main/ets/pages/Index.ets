import nativeKernel from 'libentry.so';

const ITERATIONS: number = 1000000;

@Entry
@Component
struct Index {
  @State checksum: number = 0;
  @State elapsedMs: number = 0;
  @State ready: boolean = false;

  runBenchmark(): void {
    const start: number = Date.now();
    this.checksum = nativeKernel.axpyBenchmark(ITERATIONS);
    this.elapsedMs = Date.now() - start;
    this.ready = true;
  }

  build() {
    Column({ space: 18 }) {
      Text('ArkTS + C++ NDK')
        .fontSize(30)
        .fontWeight(FontWeight.Bold)
        .fontColor('#E6EDF3')

      Text('上层业务与 UI 用 ArkTS，热点计算下沉 C++')
        .fontSize(14)
        .fontColor('#8B949E')
        .textAlign(TextAlign.Center)

      Button('运行 1,000,000 次 axpy')
        .width('70%')
        .height(46)
        .onClick(() => this.runBenchmark())

      if (this.ready) {
        Text(`校验和: ${this.checksum.toFixed(3)}`)
          .fontSize(18)
          .fontColor('#FF6B35')
        Text(`耗时: ${this.elapsedMs} ms`)
          .fontSize(14)
          .fontColor('#8B949E')
      }
    }
    .width('100%')
    .height('100%')
    .padding(24)
    .justifyContent(FlexAlign.Center)
    .backgroundColor('#0B0F14')
  }
}
