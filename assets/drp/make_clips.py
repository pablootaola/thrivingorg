# Generates the Dr. P "sip" and "pour" clips with Wan 2.2 image-to-video
# (first frame = last frame = the still, so each clip loops back cleanly).
# Run as a Hugging Face Job: flavor h200, timeout 90m, secret HF_TOKEN.
# Deps: torch diffusers>=0.35 transformers accelerate ftfy sentencepiece
#       imageio imageio-ffmpeg pillow huggingface_hub requests
# Output: mp4 + 4x4 WebP frame sheets in the private dataset
#         DrPabloOtaola/drp-mate-animation
import os, io, time, math, traceback, requests, torch
from PIL import Image
from diffusers import WanImageToVideoPipeline
from diffusers.utils import export_to_video
from huggingface_hub import HfApi

URL = 'https://raw.githubusercontent.com/pablootaola/thrivingorg/claude/awesome-wright-023ml8/assets/drp/drp-mate-still.png'
W, H = 672, 576
img = Image.open(io.BytesIO(requests.get(URL, timeout=60).content)).convert('RGB').resize((W, H), Image.LANCZOS)
pipe = WanImageToVideoPipeline.from_pretrained('Wan-AI/Wan2.2-I2V-A14B-Diffusers', torch_dtype=torch.bfloat16).to('cuda')
NEG = 'oversaturated, overexposed, static, blurry details, subtitles, worst quality, low quality, JPEG artifacts, ugly, deformed, extra fingers, badly drawn hands, badly drawn face, fused fingers, cluttered background, camera movement, zoom, background change, extra hands, extra objects, text'
CLIPS = {
    'sip': '2D cartoon illustration, flat clean line art, plain white background, static locked-off camera. The smiling man with glasses slowly raises the mate gourd in his right hand up to his mouth, puts his lips on the silver metal straw and takes a slow sip with his eyes gently closed, then lowers the gourd back down to exactly where it started and smiles again. His other arm and the silver thermos do not move. Smooth, gentle, natural motion.',
    'pour': '2D cartoon illustration, flat clean line art, plain white background, static locked-off camera. The smiling man with glasses lifts the silver thermos from under his left arm, tilts it over the mate gourd he holds in his right hand and pours a thin stream of steaming hot water into the gourd, then tucks the thermos back under his arm exactly where it started and smiles. Smooth, gentle, natural motion.',
}
api = HfApi(token=os.environ['HF_TOKEN'])
REPO = 'DrPabloOtaola/drp-mate-animation'
os.makedirs('out', exist_ok=True)
for name, prompt in CLIPS.items():
    for attempt in ('flf', 'i2v'):
        try:
            g = torch.Generator('cuda').manual_seed(42)
            kw = dict(image=img, prompt=prompt, negative_prompt=NEG, height=H, width=W, num_frames=81,
                      guidance_scale=3.5, guidance_scale_2=3.5, num_inference_steps=40, generator=g, output_type='pil')
            if attempt == 'flf':
                kw['last_image'] = img
            frames = pipe(**kw).frames[0]
            break
        except Exception as e:
            traceback.print_exc(); print(name, attempt, 'FAILED', e, flush=True)
    export_to_video(frames, f'out/{name}.mp4', fps=16)
    per = 16
    for s in range(math.ceil(len(frames) / per)):
        sheet = Image.new('RGB', (W * 4, H * 4), 'white')
        for i, f in enumerate(frames[s * per:(s + 1) * per]):
            sheet.paste(f.convert('RGB'), ((i % 4) * W, (i // 4) * H))
        sheet.save(f'out/{name}_sheet{s}.webp', quality=90, method=6)
    open(f'out/{name}_meta.txt', 'w').write(f'{attempt} frames={len(frames)} w={W} h={H} fps=16 per_sheet={per}\n')
    api.upload_folder(folder_path='out', repo_id=REPO, repo_type='dataset', commit_message=f'{name} clip')
    print('uploaded', name, flush=True)
print('DONE', flush=True)
