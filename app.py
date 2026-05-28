import gradio as gr
import torch
import torchvision.transforms as transforms
import torchvision.models as models
from PIL import Image
import numpy as np
import onnxruntime as ort
import os
from model import SimpleCNN

# ---------- 全局配置 ----------
device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
cifar10_classes = ['airplane', 'automobile', 'bird', 'cat', 'deer',
                   'dog', 'frog', 'horse', 'ship', 'truck']

# ---------- ImageNet 预训练分类 ----------
imagenet_model = models.resnet18(weights=models.ResNet18_Weights.IMAGENET1K_V1)
imagenet_model.eval()
imagenet_model.to(device)
# ImageNet 预处理
imagenet_transform = transforms.Compose([
    transforms.Resize(256),
    transforms.CenterCrop(224),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
])
# 加载 ImageNet 标签
import json
import urllib.request
labels_url = "https://raw.githubusercontent.com/pytorch/hub/master/imagenet_classes.txt"
with urllib.request.urlopen(labels_url) as f:
    imagenet_labels = [line.decode('utf-8').strip() for line in f.readlines()]

def predict_imagenet(img):
    """使用 ResNet18 进行 ImageNet 分类"""
    img_tensor = imagenet_transform(img).unsqueeze(0).to(device)
    with torch.no_grad():
        outputs = imagenet_model(img_tensor)
        probabilities = torch.nn.functional.softmax(outputs[0], dim=0)
    top5_prob, top5_idx = torch.topk(probabilities, 5)
    result = {imagenet_labels[idx]: float(prob) for prob, idx in zip(top5_prob, top5_idx)}
    return result

# ---------- CIFAR-10 内置模型 ----------
cifar_model = SimpleCNN(num_classes=10)
if os.path.exists('models/cifar10_model.pth'):
    cifar_model.load_state_dict(torch.load('models/cifar10_model.pth', map_location=device))
    cifar_model.to(device)
    cifar_model.eval()
else:
    print("Warning: CIFAR-10 model not found. Please run train.py first.")
cifar_transform = transforms.Compose([
    transforms.Resize(32),
    transforms.ToTensor(),
    transforms.Normalize((0.4914, 0.4822, 0.4465), (0.2023, 0.1994, 0.2010))
])

def predict_cifar10(img):
    """使用训练好的 CIFAR-10 模型进行分类"""
    img_tensor = cifar_transform(img).unsqueeze(0).to(device)
    with torch.no_grad():
        outputs = cifar_model(img_tensor)
        probabilities = torch.nn.functional.softmax(outputs[0], dim=0)
    top5_prob, top5_idx = torch.topk(probabilities, 5)
    result = {cifar10_classes[idx]: float(prob) for prob, idx in zip(top5_prob, top5_idx)}
    return result

# ---------- 导入模型推理（支持 .pt 或 .onnx）----------
def import_model_and_predict(model_file, img):
    """加载用户上传的 .pt 或 .onnx 模型，对图片进行 CIFAR-10 分类"""
    if model_file is None or img is None:
        return "请上传模型文件和图片"

    # 预处理图片
    img_tensor = cifar_transform(img).unsqueeze(0)  # shape: (1,3,32,32)

    # 根据文件扩展名选择推理后端
    if model_file.name.endswith('.pt'):
        # 加载 PyTorch 模型（必须与 SimpleCNN 结构一致）
        model = SimpleCNN(num_classes=10)
        model.load_state_dict(torch.load(model_file.name, map_location=device))
        model.to(device)
        model.eval()
        with torch.no_grad():
            outputs = model(img_tensor.to(device))
            prob = torch.nn.functional.softmax(outputs[0], dim=0).cpu().numpy()
    elif model_file.name.endswith('.onnx'):
        # 使用 ONNX Runtime
        sess = ort.InferenceSession(model_file.name)
        ort_inputs = {sess.get_inputs()[0].name: img_tensor.numpy()}
        ort_outputs = sess.run(None, ort_inputs)
        prob = torch.nn.functional.softmax(torch.tensor(ort_outputs[0][0]), dim=0).numpy()
    else:
        return "不支持的模型格式，请上传 .pt 或 .onnx 文件"

    top5_idx = np.argsort(prob)[::-1][:5]
    result = {cifar10_classes[idx]: float(prob[idx]) for idx in top5_idx}
    return result

# ---------- Gradio 界面 ----------
with gr.Blocks(title="深度学习图像分类演示") as demo:
    gr.Markdown("# 深度学习综合项目：图像分类 + 模型导入")
    gr.Markdown("基于 PyTorch 完成训练、推理、可视化，支持上传图片和导入 `.pt` / `.onnx` 模型")

    with gr.Tabs():
        with gr.TabItem("📷 ImageNet 分类 (ResNet18)"):
            gr.Markdown("使用预训练 ResNet18 识别 1000 类物体")
            with gr.Row():
                input_imagenet = gr.Image(type="pil", label="上传图片")
                output_imagenet = gr.Label(num_top_classes=5, label="Top-5 预测结果")
            input_imagenet.change(fn=predict_imagenet, inputs=input_imagenet, outputs=output_imagenet)

        with gr.TabItem("🐱 CIFAR-10 分类 (内置模型)"):
            gr.Markdown("使用训练好的简易 CNN 模型（CIFAR-10 数据集）")
            with gr.Row():
                input_cifar = gr.Image(type="pil", label="上传图片")
                output_cifar = gr.Label(num_top_classes=5, label="Top-5 预测结果")
            input_cifar.change(fn=predict_cifar10, inputs=input_cifar, outputs=output_cifar)

        with gr.TabItem("🔌 导入模型推理 (CIFAR-10)"):
            gr.Markdown("上传自定义的 `.pt` 或 `.onnx` 模型文件 + 图片，进行 CIFAR-10 分类")
            gr.Markdown("> **注意**：`.pt` 模型需与 `SimpleCNN` 结构完全一致；`.onnx` 模型输入应为 `(1,3,32,32)`，输出 10 维 logits。")
            with gr.Row():
                model_file = gr.File(label="上传模型文件 (.pt 或 .onnx)", file_types=[".pt", ".onnx"])
                input_import = gr.Image(type="pil", label="上传待识别图片")
            output_import = gr.Label(num_top_classes=5, label="预测结果")
            btn = gr.Button("开始推理")
            btn.click(fn=import_model_and_predict, inputs=[model_file, input_import], outputs=output_import)

    gr.Markdown("---")
    gr.Markdown("📌 **项目说明** | [GitHub 仓库](https://github.com/yourname/simple_deeplearning_project) | [视频演示](https://youtu.be/xxxx) | [PPT 下载](assets/ppt.pdf)")

if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0", share=True)