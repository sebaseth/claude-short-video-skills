// Person segmentation masks with Apple Vision.
// Usage: swift person_mask.swift <frames_dir> <masks_dir>   (PNG in, grayscale PNG out, same names)
import Vision
import AppKit
import CoreImage
let a = CommandLine.arguments
let fm = FileManager.default
let files = try! fm.contentsOfDirectory(atPath: a[1]).filter{$0.hasSuffix(".png")}.sorted()
let ctx = CIContext()
let req = VNGeneratePersonSegmentationRequest()
req.qualityLevel = .accurate
req.outputPixelFormat = kCVPixelFormatType_OneComponent8
for f in files {
  autoreleasepool {
    let img = CIImage(contentsOf: URL(fileURLWithPath: a[1]+"/"+f))!
    try! VNImageRequestHandler(ciImage: img).perform([req])
    var m = CIImage(cvPixelBuffer: req.results!.first!.pixelBuffer)
    m = m.transformed(by: CGAffineTransform(scaleX: img.extent.width/m.extent.width, y: img.extent.height/m.extent.height))
    let cg = ctx.createCGImage(m, from: img.extent)!
    try! NSBitmapImageRep(cgImage: cg).representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: a[2]+"/"+f))
  }
}
