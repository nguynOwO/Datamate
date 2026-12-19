"""Single-process, two-GPU QLoRA; run smoke steps first. No network or silent truncation."""
import argparse,json,os
from pathlib import Path
from build_sft import encode_example
from dual_gpu_utils import qwen_device_map

def main(a):
    os.environ['HF_HUB_OFFLINE']='1';os.environ['TRANSFORMERS_OFFLINE']='1'
    import torch
    from transformers import AutoTokenizer,AutoModelForCausalLM,BitsAndBytesConfig,Trainer,TrainingArguments,DataCollatorForSeq2Seq,set_seed
    from peft import LoraConfig,get_peft_model,prepare_model_for_kbit_training
    from completion_trainer import CompletionTrainer
    from transformers import AutoConfig
    from torch.nn.attention import sdpa_kernel,SDPBackend
    import transformers.integrations.sdpa_attention as sdpa_impl
    if torch.cuda.device_count()!=2:raise RuntimeError('Expose exactly two GPUs: CUDA_VISIBLE_DEVICES=0,1')
    if int(os.environ.get('WORLD_SIZE','1'))!=1:raise RuntimeError('Launch with python, not torchrun or distributed accelerate')
    if not hasattr(sdpa_impl,'use_gqa_in_sdpa'):raise RuntimeError('Unsupported Transformers SDPA implementation')
    sdpa_impl.use_gqa_in_sdpa=lambda attention_mask,key:False
    device_map=qwen_device_map(AutoConfig.from_pretrained(a.model,local_files_only=True,trust_remote_code=False))
    print('Device map:',device_map,flush=True)
    set_seed(42)
    tok=AutoTokenizer.from_pretrained(a.model,local_files_only=True,trust_remote_code=False)
    if tok.pad_token_id is None:tok.pad_token=tok.eos_token
    tok.padding_side='right';parts={};stats={}
    for name in ['train','eval']:
        rows=[json.loads(x) for x in (Path(a.data)/(name+'.jsonl')).read_text(encoding='utf-8').splitlines()]
        encoded=[encode_example(tok,r,a.max_length) for r in rows]
        parts[name]=[r for r in encoded if r is not None];stats[name]={'total':len(rows),'retained':len(parts[name]),'too_long':sum(r is None for r in encoded)}

    if a.steps>0:
        parts['train']=sorted(parts['train'],key=lambda x:len(x['input_ids']),reverse=True)[:8]
        parts['eval']=sorted(parts['eval'],key=lambda x:len(x['input_ids']),reverse=True)[:2]
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    (out/'tokenization.json').write_text(json.dumps(stats,indent=2));print(stats,flush=True)
    for name in ['train','eval']:
        if not parts[name]:raise ValueError(f'No {name} examples fit max-length={a.max_length}. See tokenization.json; run profile_sft.py before choosing a larger limit.')
    cfg=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type='nf4',bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.float16)
    model=AutoModelForCausalLM.from_pretrained(a.model,local_files_only=True,trust_remote_code=False,quantization_config=cfg,device_map=device_map,torch_dtype=torch.float16,attn_implementation='sdpa')
    model.config.use_cache=False
    model=prepare_model_for_kbit_training(model,use_gradient_checkpointing=True)
    for layer in [model.get_input_embeddings(),model.get_output_embeddings()]:
        if any(p.requires_grad for p in layer.parameters()):raise ValueError('Expected frozen embedding')
        layer.to(dtype=torch.float16)
    torch.cuda.empty_cache()
    model=get_peft_model(model,LoraConfig(r=8,lora_alpha=16,lora_dropout=0.05,target_modules=['q_proj','v_proj'],task_type='CAUSAL_LM'))
    model.is_parallelizable=True;model.model_parallel=True
    model.print_trainable_parameters()
    trainable,total=model.get_nb_trainable_parameters()
    if total>15_000_000_000:raise ValueError("Model plus adapter exceeds 15B parameters")
    (out/"parameters.json").write_text(json.dumps({"trainable":trainable,"total_including_adapter":total},indent=2))
    args=TrainingArguments(output_dir=str(out/'checkpoints'),per_device_train_batch_size=1,per_device_eval_batch_size=1,gradient_accumulation_steps=8,learning_rate=1e-4,num_train_epochs=1,max_steps=a.steps,fp16=True,gradient_checkpointing=True,optim='adamw_torch',logging_steps=1,save_strategy='epoch',save_total_limit=1,eval_strategy='epoch',prediction_loss_only=True,report_to='none',seed=42)
    trainer=CompletionTrainer(model=model,args=args,train_dataset=parts['train'],eval_dataset=parts['eval'],data_collator=DataCollatorForSeq2Seq(tok,padding=True,label_pad_token_id=-100))
    if trainer.args.n_gpu!=1 or not trainer.is_model_parallel:
        raise RuntimeError('Trainer must use model parallelism, never DataParallel')
    def gpu_report():
        return {str(i):{'name':torch.cuda.get_device_name(i),'allocated':torch.cuda.memory_allocated(i),'peak_allocated':torch.cuda.max_memory_allocated(i)} for i in range(2)}
    print('GPU memory before:',gpu_report(),flush=True)
    (out/'device-map.json').write_text(json.dumps(device_map,indent=2))
    for i in range(2):torch.cuda.reset_peak_memory_stats(i)
    try:
        with sdpa_kernel(SDPBackend.EFFICIENT_ATTENTION):
            result=trainer.train()
        model.save_pretrained(out/'adapter');tok.save_pretrained(out/'adapter')
    finally:
        (out/'gpu-memory.json').write_text(json.dumps(gpu_report(),indent=2))
        print('GPU memory after:',gpu_report(),flush=True)
    (out/'training.json').write_text(json.dumps({'metrics':result.metrics,'settings':vars(a),'tokenization':stats,'smoke_only':a.steps>0},indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--model',required=True);p.add_argument('--data',required=True);p.add_argument('--output',required=True);p.add_argument('--steps',type=int,default=-1);p.add_argument('--max-length',type=int,default=8192);main(p.parse_args())
