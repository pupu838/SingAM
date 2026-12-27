from pathlib import Path
from queue import Queue, Empty, Full
from threading import Event, Thread
from contextlib import ExitStack
import time
import numpy as np
import soxr
import audio_win as win

RATE = 44100
SIZE = 255*1024
STEP = 238140
OVERLAP = SIZE-STEP

def mdx():
    import torch
    import onnxruntime as ort
    torch.set_num_threads(4)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 4
    model = Path(__file__).parent/'models'/'UVR-MDX-NET-Inst_HQ_3.onnx'
    session = ort.InferenceSession(str(model),options,providers=['CPUExecutionProvider'])
    window = torch.hann_window(6144)
    def separate(part):
        spec = torch.stft(torch.from_numpy(part.T.copy()),6144,1024,window=window,return_complex=True)
        x = torch.view_as_real(spec).permute(0,3,1,2).reshape(1,4,3073,256)[:,:,:3072].contiguous()
        x[:,:,:3] = 0
        pred = session.run(None,{session.get_inputs()[0].name:x.numpy()})[0]
        z = torch.nn.functional.pad(torch.from_numpy(pred),(0,0,0,1)).reshape(2,2,3073,256)
        y = torch.istft(torch.complex(z[:,0],z[:,1]),6144,1024,window=window)
        return y.numpy().T*1.022
    return separate

class Player:
    def __init__(self,source,target,ai,level):
        self.source,self.target,self.ai,self.level = source,target,ai,level
        self.stop = Event()
        self.connected = Event()
        self.waiting = ''
        self.input = Queue(1500)
        self.output = Queue(1800)
        self.status = '正在启动'
        self.error = ''
        self.peak = 0
        self.signal = 0
        self.threads = []

    def start(self):
        for job in (self.capture,self.render,self.process):
            thread = Thread(target=self.guard,args=(job,),daemon=True)
            self.threads.append(thread)
            thread.start()

    def guard(self,job):
        try:
            if job != self.capture:
                while not self.connected.wait(.1):
                    if self.stop.is_set():
                        return
            if not self.stop.is_set():
                job()
        except Exception as exc:
            self.error = '处理跟不上播放，请换用轻量模式。' if isinstance(exc,Full) else job.__name__.replace('capture','读取音乐').replace('render','播放伴奏').replace('process','消人声')+' · '+str(exc)
            self.stop.set()

    def capture(self):
        with ExitStack() as stack:
            for attempt in range(30):
                if self.stop.is_set():
                    return
                try:
                    _,service,rate,_ = stack.enter_context(win.stream(self.source,True,self.source.startswith('{0.0.1.')))
                    break
                except OSError as exc:
                    if '8889000A' not in str(exc):
                        raise
                    self.waiting = '设备被占用，请完全退出 Apple Music，正在重试…'
                    self.stop.wait(1)
            else:
                raise RuntimeError('设备仍被占用，请退出 Apple Music 后重试。')
            self.waiting = ''
            self.connected.set()
            convert = soxr.ResampleStream(rate,RATE,2)
            for data in win.packets(service,self.stop,rate):
                self.peak = float(np.max(np.abs(data)))
                if self.peak>.0001:
                    self.signal = time.monotonic()
                if self.signal and time.monotonic()-self.signal < (7 if self.ai else .25):
                    block = convert.resample_chunk(data)
                    if len(block):
                        self.input.put_nowait(block)

    def process(self):
        self.status = '正在加载 MDX' if self.ai else '等待播放'
        separate = mdx() if self.ai else None
        size,step = (SIZE,STEP) if self.ai else (2048,1024)
        fade = np.linspace(0,1,size-step,dtype=np.float32)[:,None]
        tail = np.zeros_like(fade)
        buf = np.empty((size,2),np.float32)
        filled = 0
        freq = np.fft.rfftfreq(size,1/RATE)
        band = (freq>=170)&(freq<=8000)
        self.status = '等待 Apple Music 播放'
        while not self.stop.is_set():
            try:
                data = self.input.get(timeout=.1)
            except Empty:
                continue
            while len(data) and not self.stop.is_set():
                count = min(len(data),size-filled)
                buf[filled:filled+count] = data[:count]
                filled += count
                data = data[count:]
                if filled<size:
                    if self.ai and self.output.empty():
                        self.status = f'缓冲中  {filled/RATE:.1f} / 5.9 秒'
                    continue
                if self.ai:
                    self.status = '正在分离人声'
                    backing = separate(buf)
                else:
                    left,right = np.fft.rfft(buf,axis=0).T
                    mid,side = (left+right)*.5,(left-right)*.5
                    mid[band] *= np.clip(1.5*np.abs(side[band])/(np.abs(mid[band])+1e-10),.15,1)
                    backing = np.fft.irfft([mid+side,mid-side]).T.astype(np.float32)
                backing[:size-step] = backing[:size-step]*fade+tail
                tail = backing[step:]*(1-fade)
                for i in range(0,step,1024):
                    end = min(i+1024,step)
                    self.output.put_nowait((buf[i:end].copy(),backing[i:end].copy()))
                self.status = '伴奏播放中'
                buf[:size-step] = buf[step:].copy()
                filled = size-step

    def render(self):
        with win.stream(self.target,False) as (client,service,rate,capacity):
            convert = soxr.ResampleStream(RATE,rate,2)
            level = self.level
            while not self.stop.is_set():
                try:
                    raw,backing = self.output.get(timeout=.1)
                except Empty:
                    continue
                gain = np.linspace(level,self.level,len(raw),dtype=np.float32)[:,None]
                level = gain[-1,0]
                mix = backing+(raw-backing)*gain
                samples = convert.resample_chunk(np.clip(mix,-1,1))
                win.write(client,service,capacity,samples,self.stop)

