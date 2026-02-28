import torch
import mlx.core as mx
import time

def check_pytorch():
    print(f"--- PyTorch {torch.__version__} ---")
    if torch.backends.mps.is_available():
        print("✅ MPS (Metal Performance Shaders) is available.")
        if torch.backends.mps.is_built():
            print("✅ PyTorch was built with MPS support.")
            
        # Test tensor operation
        try:
            device = torch.device("mps")
            x = torch.ones(5, device=device)
            y = x * 2
            print(f"✅ Tensor operation on MPS successful: {y}")
        except Exception as e:
            print(f"❌ Tensor operation on MPS failed: {e}")
    else:
        print("❌ MPS not available. Check your macOS version and hardware.")

def check_mlx():
    print(f"\n--- MLX {mx.__version__ if hasattr(mx, '__version__') else 'Unknown'} ---")
    try:
        a = mx.array([1, 2, 3, 4])
        b = mx.array([1, 1, 1, 1])
        c = a + b
        mx.eval(c)
        print(f"✅ MLX array operation successful: {c}")
        print(f"✅ Default device: {mx.default_device()}")
    except Exception as e:
        print(f"❌ MLX operation failed: {e}")

if __name__ == "__main__":
    check_pytorch()
    check_mlx()
