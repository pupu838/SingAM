"""Shared-mode Windows audio endpoints. Capture uses render loopback only."""
import ctypes as c
import uuid
import time

from contextlib import contextmanager
import numpy as np

ole = c.OleDLL('ole32')
P, U, L = c.c_void_p, c.c_uint32, c.c_int64
ref = c.byref

def guid(value):
    return (c.c_byte * 16).from_buffer_copy(uuid.UUID(value).bytes_le)

def call(obj, slot, types=(), *args):
    ptr = c.cast(obj, c.POINTER(c.POINTER(P)))[0][slot]
    fn = c.WINFUNCTYPE(c.c_long, P, *types)(ptr)
    hr = fn(obj, *args)
    if hr < 0:
        raise OSError(f'Windows 音频错误 0x{hr & 0xffffffff:08X}，请刷新设备或重新连接耳机。')
    return hr

@contextmanager
def resources():
    ole.CoInitializeEx(None, 2)
    pointers = []
    def new():
        p = P()
        pointers.append(p)
        return p
    try:
        enum = new()
        ole.CoCreateInstance(guid('BCDE0395-E52F-467C-8E3D-C4579291692E'),None,1,
                             guid('A95664D2-9614-4F35-A746-DE8DB63617E6'),ref(enum))
        yield enum,new
    finally:
        for p in reversed(pointers):
            if p:
                call(p,2)
        ole.CoUninitialize()

def devices(flow=0):
    result = {}
    with resources() as (enum,new):
        coll = new()
        call(enum,3,[U,U,P],flow,1,ref(coll))
        n = U()
        call(coll,3,[P],ref(n))
        for i in range(n.value):
            dev,store = new(),new()
            call(coll,4,[U,P],i,ref(dev))
            ident = P()
            call(dev,5,[P],ref(ident))
            key = c.wstring_at(ident)
            c.windll.ole32.CoTaskMemFree(ident)
            call(dev,4,[U,P],0,ref(store))
            prop = c.create_string_buffer(uuid.UUID('a45c254e-df1c-4efd-8020-67d146a850e0').bytes_le + (14).to_bytes(4,'little'))
            val = c.create_string_buffer(24)
            call(store,5,[P,P],prop,val)
            try:
                if c.c_ushort.from_buffer(val).value == 31:
                    name = c.wstring_at(P.from_buffer(val,8).value)
                    if name in result:
                        name += f' ({i+1})'
                    result[name] = key
            finally:
                ole.PropVariantClear(val)
    return result

@contextmanager
def stream(key, capture, direct=False):
    with resources() as (enum,new):
        dev,client,service = new(),new(),new()
        call(enum,5,[c.c_wchar_p,P],key,ref(dev))
        call(dev,3,[P,U,P,P],guid('1CB9AD4C-DBFA-4c32-B178-C2F568A703B2'),23,None,ref(client))
        fmt = P()
        call(client,8,[P],ref(fmt))
        try:
            fields = c.cast(fmt,c.POINTER(c.c_ushort))
            channels = fields[1]
            rate = U.from_address(fmt.value+4).value
            if channels != 2 or fields[7]!=32 or (fields[0]!=3 and not (fields[0]==65534 and fields[12]==3)):
                raise ValueError('请在 Windows 声音设置中选择双声道立体声设备。')
            call(client,3,[U,U,L,L,P,P],0,0x20000 if capture and not direct else 0,1500000,0,fmt,None)
        finally:
            c.windll.ole32.CoTaskMemFree(fmt)
        iid = 'C8ADBD64-E71E-48a0-A4DE-185C395CD317' if capture else 'F294ACFC-3146-4483-A7BF-ADDCA7C260E2'
        call(client,14,[P,P],guid(iid),ref(service))
        capacity = U()
        call(client,4,[P],ref(capacity))
        call(client,10)
        try:
            yield client, service, rate, capacity.value
        finally:
            call(client,11)

def packets(service, stop, rate):
    last = time.monotonic()
    n,flags,ptr = U(),U(),P()
    while not stop.is_set():
        call(service,5,[P],ref(n))
        if not n.value:
            if time.monotonic()-last > .06:
                yield np.zeros((rate//100,2),np.float32)
                stop.wait(.01)
            else:
                stop.wait(.005)
            continue
        last = time.monotonic()
        call(service,3,[P,P,P,P,P],ref(ptr),ref(n),ref(flags),None,None)
        try:
            if flags.value & 2:
                data = np.zeros((n.value,2),np.float32)
            else:
                data = np.frombuffer(c.string_at(ptr,n.value*8),np.float32).reshape(-1,2)
        finally:
            call(service,4,[U],n.value)
        yield data

def write(client,service,capacity,data,stop):
    data = np.ascontiguousarray(data,dtype=np.float32)
    ptr,padding = P(),U()
    pos = 0
    while pos<len(data) and not stop.is_set():
        call(client,6,[P],ref(padding))
        count = min(capacity-padding.value,len(data)-pos)
        if count<=0:
            stop.wait(.005)
            continue
        call(service,3,[U,P],count,ref(ptr))
        c.memmove(ptr,data.ctypes.data + pos*8,count*8)
        call(service,4,[U,U],count,0)
        pos += count



