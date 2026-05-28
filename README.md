# 简易深度学习综合项目 – 图像分类与模型导入

本项目基于 PyTorch 实现了完整的深度学习流程：数据处理、模型训练、推理、可视化，并提供 **Gradio** 交互界面。支持 ImageNet 预训练分类、CIFAR-10 自定义分类，以及用户上传 `.pt` / `.onnx` 模型进行实时推理。

## ✨ 主要特性
- ✅ 完整训练脚本（CIFAR-10），自动保存模型与 ONNX 格式
- ✅ 训练曲线可视化（损失/准确率）
- ✅ 前端支持三种模式：ImageNet 分类、CIFAR-10 内置模型分类、**导入用户模型推理**
- ✅ 模型导入支持 `.pt`（PyTorch）和 `.onnx`（ONNX Runtime）
- ✅ 易于扩展，依赖清晰

## 📦 预训练模型出处
- **ImageNet 预训练 ResNet18**：来自 `torchvision.models`，权重为官方 ImageNet 预训练权重
- **CIFAR-10 简易 CNN**：通过运行 `train.py` 从头训练获得（无外部预训练依赖）

## 🚀 快速开始

### 1. 环境配置
```bash
git clone https://github.com/yourname/simple_deeplearning_project.git
cd simple_deeplearning_project
pip install -r requirements.txt