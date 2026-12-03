"""Generate a lightweight ONNX color classifier for DeepStream secondary nvinfer."""
import os
import numpy as np
import onnx
from onnx import TensorProto, helper

COLOR_PROTOTYPES = [
    ("white", [0.85, 0.85, 0.85]),
    ("black", [0.12, 0.12, 0.12]),
    ("silver", [0.65, 0.67, 0.70]),
    ("grey", [0.42, 0.43, 0.45]),
    ("red", [0.75, 0.18, 0.18]),
    ("blue", [0.18, 0.35, 0.75]),
    ("green", [0.18, 0.58, 0.25]),
    ("yellow", [0.82, 0.75, 0.18]),
]


def main():
    os.makedirs("models", exist_ok=True)

    labels_path = os.path.join("models", "labels_color.txt")
    with open(labels_path, "w", encoding="utf-8") as f:
        f.write(";".join(name for name, _ in COLOR_PROTOTYPES) + "\n")

    prototypes = np.array([rgb for _, rgb in COLOR_PROTOTYPES], dtype=np.float32)  # (8, 3)
    scale = np.float32(15.0)
    weights = (2.0 * scale * prototypes.T).astype(np.float32)  # (3, 8)
    biases = (-scale * np.sum(prototypes ** 2, axis=1)).astype(np.float32)  # (8,)

    input_tensor = helper.make_tensor_value_info("input", TensorProto.FLOAT, ["N", 3, 64, 64])
    output_tensor = helper.make_tensor_value_info("probs", TensorProto.FLOAT, ["N", len(COLOR_PROTOTYPES)])

    starts = helper.make_tensor("starts", TensorProto.INT64, [2], [16, 16])
    ends = helper.make_tensor("ends", TensorProto.INT64, [2], [48, 48])
    axes_crop = helper.make_tensor("axes_crop", TensorProto.INT64, [2], [2, 3])
    w_init = helper.make_tensor("W", TensorProto.FLOAT, [3, len(COLOR_PROTOTYPES)], weights.flatten().tolist())
    b_init = helper.make_tensor("B", TensorProto.FLOAT, [len(COLOR_PROTOTYPES)], biases.tolist())

    nodes = [
        helper.make_node("Slice", ["input", "starts", "ends", "axes_crop"], ["cropped"]),
        helper.make_node("ReduceMean", ["cropped"], ["mean_rgb"], axes=[2, 3], keepdims=0),
        helper.make_node("Gemm", ["mean_rgb", "W", "B"], ["logits"]),
        helper.make_node("Softmax", ["logits"], ["probs"], axis=1),
    ]

    graph = helper.make_graph(
        nodes,
        "vehicle_color_classifier",
        [input_tensor],
        [output_tensor],
        initializer=[starts, ends, axes_crop, w_init, b_init],
    )
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 13)])
    model.ir_version = 8
    onnx.checker.check_model(model)

    onnx_path = os.path.join("models", "color_classifier.onnx")
    onnx.save(model, onnx_path)
    print(f"Saved {onnx_path} and {labels_path}")


if __name__ == "__main__":
    main()
