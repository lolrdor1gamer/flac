import argparse
import os

def read_sample(f, bytes_per_sample):
    b = f.read(bytes_per_sample)
    if len(b) != bytes_per_sample:
        return None
    val = int.from_bytes(b, byteorder='little', signed=False)
    # convert to signed
    sign_bit = 1 << (bytes_per_sample*8 - 1)
    if val & sign_bit:
        val -= 1 << (bytes_per_sample*8)
    return val


def main():
    p = argparse.ArgumentParser()
    p.add_argument('orig')
    p.add_argument('dec')
    p.add_argument('--channels', '-c', type=int, required=True)
    p.add_argument('--bps', type=int, required=True, help='bits per sample, e.g. 24')
    p.add_argument('--zero-bits', type=int, default=4)
    p.add_argument('--max-frames', type=int, default=None, help='Limit number of frames to check (frame = samples per channel)')
    args = p.parse_args()

    bytes_per_sample = (args.bps + 7) // 8
    frame_size = bytes_per_sample * args.channels

    orig_size = os.path.getsize(args.orig)
    dec_size = os.path.getsize(args.dec)

    if orig_size != dec_size:
        print(f"Warning: file sizes differ: orig={orig_size} dec={dec_size}")

    total_frames = min(orig_size, dec_size) // frame_size
    if args.max_frames:
        total_frames = min(total_frames, args.max_frames)

    mask = (1 << args.zero_bits) - 1

    total_samples = 0
    dec_nonzero_lsbs = 0
    orig_nonzero_lsbs = 0
    corrected = 0
    corrupted = 0
    first_diffs = []

    with open(args.orig, 'rb') as fo, open(args.dec, 'rb') as fd:
        for frame_index in range(total_frames):
            for ch in range(args.channels):
                s_orig = read_sample(fo, bytes_per_sample)
                s_dec = read_sample(fd, bytes_per_sample)
                if s_orig is None or s_dec is None:
                    break
                total_samples += 1
                o_lsb = s_orig & mask
                d_lsb = s_dec & mask
                if o_lsb != 0:
                    orig_nonzero_lsbs += 1
                    if d_lsb == 0:
                        corrected += 1
                if d_lsb != 0:
                    dec_nonzero_lsbs += 1
                    if o_lsb == 0:
                        corrupted += 1
                if o_lsb != d_lsb and len(first_diffs) < 20:
                    first_diffs.append((frame_index, ch, s_orig, s_dec, o_lsb, d_lsb))
            else:
                continue
            break

    print(f"Checked frames: {total_frames}, samples: {total_samples}")
    print(f"zero-bits={args.zero_bits}, mask=0x{mask:X}")
    print(f"Original samples with non-zero LSBs: {orig_nonzero_lsbs}")
    print(f"Decoded samples with non-zero LSBs:  {dec_nonzero_lsbs}")
    print(f"Samples that were corrected (orig had non-zero LSBs, dec LSB==0): {corrected}")
    print(f"Samples that appear corrupted (orig had 0 LSBs, dec LSB!=0): {corrupted}")
    if first_diffs:
        print('\nFirst differing samples (frame,channel,orig,dec,orig_lsb,dec_lsb):')
        for fdt in first_diffs:
            idx, ch, o, d, ol, dl = fdt

            def to24hex(v):
                if v < 0:
                    v = (1 << (bytes_per_sample*8)) + v
                return f"0x{v:0{bytes_per_sample*2}X}"
            print(f"{idx},{ch}: orig={o} {to24hex(o)} lsb=0x{ol:X} -> dec={d} {to24hex(d)} lsb=0x{dl:X}")

if __name__ == '__main__':
    main()
