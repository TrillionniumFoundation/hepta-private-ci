import base64,gzip,hashlib,io,json,os,pathlib,signal,subprocess,sys,tarfile,threading,time
os.environ.update(OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",CUBLAS_WORKSPACE_CONFIG=":4096:8")
base=pathlib.Path.cwd()
root=base/"hcsn_qvi_gradient_b851_v1"
root.mkdir(exist_ok=False)
payload=base64.b64decode('H4sIAAAAAAACA+08a3PbRpL5zF+BIHV1AAlCJK1HojVSUWzZcZXXzklK9rZ0KhQIDElYIIDgoYdT+e/XPT0zGDwoOanb/XKcSkQ8Znp6evo9DaesLrLUzR+/+te1GbTj2Yz/znq/i6OToxP5TDw/OX5x9JUx++rf0OqyCgqY8qv/n800zTNjVSfJNAnuHWOZ1WkUFI/TLE0ejYpt86wIEiPlXGLcx9XGYA9BWBlJFsLz//r1nbGKWRKV7mh0tWFGnAI5U/iPZXVphFlZGTH8WkvbMSr+/o4VJTOyFb/Ni+yORUbBSlZNEZic3+XQwiyt4rRGUPnmsYxxShgSsrJEsD8W2X0aBwKvVfwAoLb1QRmvt4FjBMY2u4vT9ShYllmxhCuYEmbaZEmEb6m/gstxMBJ2xxJ4m0bQo2CrAtaaFY9GxJJAIJXWW1bwIUAxoy4ZrI+lFSsA2ipO44pN77IEOhlVEaQlELDi8F4tjB+nZZ7EKRtFLM/KuIpB8ox3VWkE0acsTjmtkCxE4gimuQuq+E6QC14SfCOKy7BgVfw5QBDOKM1gCiNMgngL/YKKA9GI12yTUWYJwIthTgGEGT+yJNkCFdlvNYcHW3mWJEZYZGU5DeGlARRNgwTQLJhRwsqDQm5UzErXeFUXBVAAOch4dXBhZMuSFXccVjnCMZxZ/gZUMOo8Z4XBgYZByvEO+XYWMDZO87oysgI6ZrAC6vefJdLZHQGjjuItp+Y2qDYjeQPbE25GqyLb0qUhnqep9tBNU/l8VachYgb7F5TGm9Fo9P7jP84vHOPV+fv3l/Dz/uzy8vzS8IxDx/jWMeaz0euLd2+uHOPXj+/Prt69f3f1T8d4/e7y1cdfPsDTi/N/nF28hu5T98gx3AX+gf/n7uji/PIcOrw+f38GI96ff3h79ZNjXP589urdh7fw/AoGuQvoPneMhQu/Mxw7my+ORj8C7NdnF//0ATfHUHc/vXv7E874/uy/AZOPH/ishzBqysfO3aPR24t3rx3j7C1fQYGbZNHMB2JiEER6zPE6eH1lj85fU/eqzhNmWbET28YKtiGGHYGNSdfM4sSxbWMiOo0MaNDzU68nUZP683efOu9sG2gesRUyKFcWpVXmQQjy6SnaBGvm4+aXHq7EPuXTRRXgSFir9/zFLTxfjOWWHFjIH+7mMc8qS2wdf1L+VlRW088eNxtqT3lHm+ZhSRUASD6IPeTWVA4Z89mp1zYuS9QpsAWy43a+o2vw4N8HSeKXOQMl4Wk7OLZamzvVN74ZXID2QT3gR0W8QiqASqOl2ZM2cFpAvFrVJfA4MtiRtszxeCFwT+NtvfWLAMTfa/ofiI2AftP+vAdAPNGBUAtXCY6uxtaL8RCMydMwCEi8aqPz0jNmqAMQ+PeeMcdrjV7ABN8bc2IIbEUQgzn5NUhqdl4UWWGZqKMjBsoQFbLSzI0ujrJtABwJ2hTVD+nhO2YqbLjYTlvbgkgpvAmhVh/YLMSVBG2qej6HJZpdZROEASpBQ3IdB36JkcTcosYR4xp9XcSRwBMUd12ksHNhZd0GeR54tw4xrsf/OpI/PfHrNLvsqStHIShbm5u89q0zwIxe/9EAVG2DPf3GwW324H/UCbBlYAg+sOo+K26tNHX/nkV1wqT0g8bwfbR/vm+VLFmBlii2nvnbXWw6RonYzmCR1WPOPNL5qyQLquNDpMtdHDLPDPPa7CNnfJn24T1rsF6W7So8bPUKGAfQ4SwFzGURWiZYoM8shYst24IbYWqwhtnil/Q2BadGeV7TlMiBwM1mNly/i/N5+EJHwkIMuEKKS/IWpHa1kXElD0sp4/iW5LWFzFIrd8AbsXukQtMsexgvSTZRFbXsjJxOSsGUntvfz9l0vniWAmfSyanTGMzHFlGuYrDWyP3ckZIiC4Su2JpxnMCY1OA/obNRgB8Tg8h3ySXQcQTx1uC3eQbnEUUhbevbY6NKDONI9KyQYwxSQMEIYYhm7XRsFDIdbLlQi0mFRPPrxuyE1ybvZN44eM07iWvRybzprEKzCzhC3vb6kYaETur5mqUMBBb22xMe1Vv5xNLFy3bBk6wDUBggkBZskIUXdrM4FGNQxTCFVW6CHDQAOpSsyxak3mgm7J7K3goRT10NSj0gUicWwXarzKIu/K8jEKafDt3JB/XAfXR/DopgCw5yYQmEhW9zZDvuid0Zt4yDctcw8ixh1PyoOwzcXn8NxH5m7AIHd8eC1bjdOS5hqcX9OhsnPrR7y4xRqHwZbz2L+qKHOQuibDepFmPhCJI7PYR/tlqhxesAoF38zCD6sMRgZ/fmaTLGLT3SQ4AIyOdUYvsElIl7BOpKE8vGcDMUBRK4AbgouF8EN6oUyG9I3ZUGRDjMAAkusod4i65PE7FNUaWJiG35CPYzynl8CBFaBDxfF8zt7sY6LmH9/rJerYCKpiCH6YgL+5n+90FcmQ6tsO3zKhLYz8FYxUUJQN64Wcr8DXjfBK5iKQTg1qxDHEftTCOgz04BLsLuGRTA6fz/Yi4WgX4vsvtS0kVMcx1TzOPwyIYL2c1OtnwCdJglPdCf/gToW5TaxliMxU43EgGOGw82MEA9sNSGNkPssXX7OFGbjvHL7WMX+ZD7f6hInwWmIUOmcKKHRr23z5IpCLlXiRgAI8Pfgw5GDYCNMkyce2EZXwY7L8FPW4w30814A04o9v8BJBL8vOpR+Z251E4+dzP4OjWLJaxVWW+t3MX0UGJR6JvjLvLpFYTSssU0CFiqXz8FTydI4s+kV5xlH/pibC3b4eHBU7HjdN7MwiMLv8k59ecwTfPVwlGelYPOVwUhIPjjzTBDJJYGE2eBiwkaRfJ4nfJI16JIaXntuq7zAaT2hthAaqWDQa0bxeSPqj1FJ5NgNtt6z+L1pipVn3vUp5Yc+hKTKgcvpjQKYv8afEMLNfJYdnHz7N56YQ9EBK02CH3hWIupvLMFpINjR7NefhLfNiNsjdnFjooFHIhfF/knirceaK9bxnK8vCpqprELz6P5ZBcGN/GcJw61zF+TWaVR4G4F2zyBvYH95FlCyt2JXCl3sls7mRcxbo3uKCwxzmgiEM/gwY7BEvDke+tf2hNLZ8xJi2ftg0XjYgY5VzDIL91ZG523bus8GNSogLjqKAHNBQc594lTMZSHrlP4X7GF5p6mGQSowtPVPe5J44qPrTmOtvvDlRhHPpI5ruqIdeAcaFOoccoVauVqNOV6oCeumngPhegOtg+k079Dr6JR0UpDW11iTmi2BkwQ3WHOHq2doNAzNmPdsRnrFnOjspHI9DGcdGZrmSsf/R7QGnw6dEnGGjhNh/TBNi/trpFoUIvLWzFDM4E1tGdjxS52A7grv0MDHbkKR07WSC+KJZ4n+HgsMii+P8vIlh+c3G8ylChQAUaWV+AiSl2rZDEu6aggeTSWLanVZWn5RcLzFzmQPfDsvWcM8ESXXj3G1MUCkdFE7EBDk+Z4Rksb0xY0sjuS03UVCgEX+AE50Z+cAAf3iwGvgAO/dJZ+lFUt+0vJLQz7MeU65R0axZLUpSSrlgTVzBpmQiUQnv/U3jVEApXwBYCmzwNaJfUDwEG8Gt4d00r5g9Pp/GbKpxt+Pz+90fShOoOSqjUMKsua4iwEbX7jNDcIWt0BoObVFO5sh+yb3dHZci07l23r+M0a9FZB8aeHA4qN5iMnMGX3mEnjN4IJQTE0a0dtr9GK9+DBzhQQ6L7AEMXWor3zNJpmqykyHfISC0ColyzJ0nUJFOVGGOcXBjjMsiJC64CZkQwP6jRQyufik8OQLaNDQ6kFxJETZvVIAGAdnF3dp5aMNxOQAbmfY+Exd7zGpSINiUgDci3haRwi4SETWHIgWk1NU/fYQWiKBi1HwBbiqTAAujsa0Ea+we2+D4qIxJsncyBAj4N1Cho1DkvvTQBuihPWFV1pcg5ODfV3U0DL+NozXmB+Uzzj6adr4B18cdR7Ac9f6scSw7nN84echRU4X8ugCjcY2Zfst5qhpwvXK5SyFePhfallL3lnB/mndHxuU5uJR1oSGzN2uyOCBtxM74cuGY4d09bh2XkWE/l6SSINJXQDZ9e4i87pDer8II0sQlTfT0xRKbagnI5IKdEBocidiBW1UijyWSdJd0e5E09Lgek7CBvb3gTVX2NNenZ9ynG46fvs4j1/DUrL7q0Hf4A6EXvwAUmLqKXSBU5ziyG+7RA8W7POPLv6xi2zVYV62mrnAkXOSN27IAC+zBBM5yBT7o0mfWFYb2uwCjzg6jvg16cOT8Wd3rROK1oOvDieaJOu3OBBFKjXbtyJ/NLqicoMtwQHNK4BiFcbIIm13Lu+fmkfOJCjJkUSKCD4h7iMuKjJnrfHkrZ4bnh3EDqUFOH/yZEYKPsMZXxwYLe3OADj4XWrP4hTuztPBiGfNWfoXA900uWNJyqJO5BY6JD3i1iAe4ZaNYdiMAhqw1sL4iC+5w4yQF+bD3MB39vd/rISbT3WXfbPokR2i3jqB1pKky6aoP0ZS+C2Flv3IeHMCEk5/9YAUAgIbAIqEX0a6FNUQ7T4eodJhqUwki1AePn+3/zQnE64V63uUdHzzgBCX6vBQ1tNOFGHFoOw+O/EQu0z1lfSWvOkYbsfuEZs41UFxZpHFM/ZGj5ZmwTcwegUShC86V9lY6nN+O9EeiQH7hwC2kENR6zd31mh7PBHA3O4EwyXjS+RiV4sQs6xcCpF2LI7YukBBNJons/pYADV1nna3QS9qqERLV1HG7kNHlChWc0rR72wmgQeoc45CLkHlqCuaSlwZdvDk7ZVpoBODy39pdN+JaaEW8tGmtFVZxLuzLR9247Z0g2sdjfZqWqHbK707DpucgPugFy8LwHaVxxJto55MlRO84N+SjfRDtx0JwADhZ08Ipxxgqznd+qk4lVDYWXRS49+HDm3Jy8cuQ5vuSvN2sqKeJS6aSVKlrbTZM+9djadeHUXaEVE2HVvKbigeRg84ENgUXvYMfp6lzohErh1HsG2CR7zGsH0GuH0hIxqguVp10+lnoVQ+Y1QeZp8SZ7Pi2wZLGMwXI+eLge9kIpwHvXqf3+rgbtWj//SAvCn67/nJ8fz427998nJ4b7++99U/32Z1UXIpnmc4pmNLEUu2CpOGU8wYNFNSkmgV7+8PjOCIq42IH9xaBD7xKEsHL7CKuUqAIeKF0aXj2m14R3JnTGwrNw1LhrY0B1Lj7d5TDXVjTaSZc3A4tkKK6D143GBJDy6Y+AWYASNtUg0NSgPOrOHuJQVMc7Tqh/eBOUmiZfy9lOZpa3SYl43nMMVdJJlwz/jC3Gdg7rG0iRVggxTqHrktN7mj1hanObtEmXVgdfSj0Y/nV+cgxpFwJYPjm7CfN/GqAgrtC0blRwgPrr8+MvFq3P/8qcz6Gyult8dHc/Cw+gkmn93GBzOwu++Y8cni2/D6ChYrA7D7+bH8/nJYfgiWs6Wi8MonEUnx+GLWfRtEM5fhObo8vwcq5W/O34xP+HVwlj5a1lYQPytM7cduFocOS8WziG/nsPNfAFvjvnt7Bjuj+YL5/hQ1fGugBwQnVrrIqtVaCJz5Dlqc2APhikt65qHwrhITF6g6echDp0WQIhDIFwKmC37Rk1BWR1f7Lss2HJ4/cWK1+jLZE+YVRgngXJtlf0NlQgRpij/InaGfXSBY1aknbHUj/eQNXie2DtX1ihSlR+vPUSyOrKSUENPFBJSoYh+kK+XjYi644CXHbcKAoB+BcvBmlpieWKxYBxKD3ZrJ0hHlMGV/roIInGQSPa26k7SI9kuDMGTENVRggCIciu91syTZJqrhn4eDb42yVcwb8ahdFoRwximb/oHdZXhUxf/WAjKobpzMXH7PH1CeNgSGvIQgPo9hS6nErgbMYi+NiBYwA/wF9yiZYJyxgXW6vqdyJYWAnB825EwkEU/x7nCAt9Hvo6L6gqR23R+Y/8xoswtlvuSRo3EZw60rfS9RwnjYWMC/DKGZIG2mXNk6RqX9VZlgr+RGppnjzHlzVBPxFhApGCJI/qYhew+LtlUFh/S3K5gBJzPV2vzmn3APKcSUqwkI+aznU7OU3LjEcWFC1FDjZ10uJ2ZBiGDhpk1cL5oszC+IX4FGa+jwDwVfjVcu2B5wg3IKnrOomQ6u5dea1dOo8qTWxpVlGn1kKWahQ4JRlkVopKo58dly0+M3EIqMEUOVmuyHZYEeQmcUzLYmKj0BhTPVKilHugBv5DmkPLV72DeaHOPdoRWuifZAdjv8TREgYBwgdvA6CGM5473E1Akt/AIyF8++lyuvd9v2eMpgQTdmMRpkKxd7EJZW5sMCnRyukYlrtgWJPSP3kxtfuXzeYMztDsO4IzpJiVEPtUxe/AQAalybMLTxcdPWz+bO17LLGuP72BBgITuC4oieCw7wVlX8T4nXENRiYrjJDD54K+Ba6/Ba9864/HvptoOc4I7LrTiM1vb+jYC5N0heggnYglu4mYbgNmC6E6dDUknARWI8Ah22nsc11j7nksBTtNAafGQWW9P3tIqLXgEQWXSWgWouvZsT/sf8xmNQ+vhXdNxJ08lV1gxjaVcKp18qKWSpQ7EpCHfDQsz9FUGIpEyzbQ3VVFc1VIiH6zZrU/hsg+6qyqtwc59vczZi62D1Nvlf0l3wpPf8rnNR3wu/0zRB04pMuA23TGxHSJcG4i7DMJbfkT4J/DDs0FJu3YugCx0kOcsjSwyLk8odb7O5wrOOCVBqjN0myNQfRWTS+co4hc3gtCql/VsGRsn4JA1svtfFOGHNcjr/MTD0xmNbGPXDdDyMz0HbVemA7ZgW+e+Iiu4s86WBWVdwJq1p5zAA58UMXA7U2VBlb6m59Y1SP+1Kd6aN5z70QEAvucAbwa0t1GGGQig+TFlMuA4kMxCnxinGVXiAHMUDmiiImUJeDcQvCb0JS4GoTL6nPLYuHrkHSBkhijTlPEMVlRb7fhjJ/cD74mAFQm+ODq2eMgoVJMeOQaCWWBT3Q17iGIIOirL/tprYsjuJ2kXMBPMq32UVrIAywO7n36HG1QX8qMa4dWD2IOS9/Gz6iAqrbn+EuJ/P0IGQPcBgwNg1nXGMwel1egSkYTU2Dsu/eAuAIpyK/IcwnEJGCOzgftLOYrp259/aecl5CdBpRFQAoP0ZGstuNEgwqUUsWpbJ2has3u/Wr1YULXAjv6gkAZ7FuBiYgDHP4kAgVsFdVL58NRC+zER5PrGOMf6T+Gzy6+dRAbVWIKA35YO7EdqLLF0JMQHwMTw1MBvqXkHt3G8S6+JGWEqlxLI1sxxTxxrAX72EbA++NoigpQxIQWAnjaiBC73YMR8ZuvRn4d5iwOT8omlqb1xt7dRXFgMAFd+disKLEZURZpVWZglHmnIcMO2gWduwjJ1IYSW6Zxpk3Ny7+Z6YD2g27BSFYxby5/f8ISAJ4y7T1TwVuRmbZytgyUeBk963AzBlPU1/gYY9XOWenNXgKJt8L51cA98Tn2weAU994CcpCoXQ1BVEszH7Be3ow7mqXypKURRymgwOS7zWz7/vB+0Ez+Oa/6tAf5FmlamJSPCkFG27W+otSAUYDzJAYhkBduinsoKGGWsQXDMQfrmtY8vS6/xJX38pxSSGpzaBZseN2qf6iwjfHokCNY8OXYwEvHmbHoo09beFO5OBk0WqRufNJ2muIb6CiHH+an7kJ78AgVJPCpClAPz54uPVx9ffXzvfuIq270HpQV7zh4qC5+4Efi1pSVZmp/PguQs7In5P6mpYk3leJEPqrthnBMpwJfsqKk5cFspAvC6Wa9mXC/Z1fkQFWfsnFmgPSQl7mN+06egvMDIih+ymzcUW/HdliGc2u/GvkLYhod5HMUpzYTpgmsYi6UyQ/vE6jCJIwYe3u7AbQBU390nuih3v3Fcc7cM7thnH00taCaIreVurkwUEP/37R9umn82IbboVuPQxNKFE2//hjson8F1012xycX5m3cfzv9+/uHKB455e3F+efk0x/DaoCFuEXX2abe3jdWT5UbzvEEoHRRMwVNdBhFJ3CdSoRjl7A40nqCjScbVx9lX+YuFpGaDja3+7QGhfv46P82eZCctxSC0zJdBO6AO/GAYFDs/ku7ON3T+3I861ZrbrKgCTP8LLPHR8bAtRvcSTMJ1O1rtgibhwFNK7Wtz+ZE5aRowsmiyOP0RY67BPW1/moxAkzSSG2TevOSqezRkFpTex4//idYNBNoS4XK3yKZNLemG2gr6uNwHLtHHtrTI37ZfcosyiASnQ3s57TSCviyJ1BOL4kYKLoYTaC+5+RqmhijaF4OHkmXfk8HrjweHh7Cn6ZGcXFEPoaDHMKhKbMQJmOcJoAo1PPomwEPo9SATvvOBBWs5LQ5vKOPVBzi5BtrcqEATPUfhCdb8X//h8Ihfm+yXQ94HPXaUB6nsbuMselyz9nBtNJYn9eZd6YdcgR0f6qzTiBePNzEl3KcqBR6Ed/5YbcA9lAeBLt37+G9bYSWjTWUoQsX68rnvPxOko3oWg8QQHo5I9a0FSWteOolPfTyEsGbPxf9hkMvs7jCYpgMAG4D2J3LWHX8KLOMv76+esY2cKQatY88ytjiHBkKoT/fmTZttuljL7p3nJuYDusZWhKa9GU4pEj1Tp+AiGP2wK/xcQTTLQ+fRKMZ/xAR3zPc9z/R9TAT4vnlKCYHRV/u2b/u2b/u2b/u2b/u2b/u2b/u2b/u2b/u2b/u2b/u2b/u2b/u2b/u2b/u2b/u2b/u2b/u2b/u2b/u2b8+2/wXzxkrDAHgAAA==')
source_manifest={'neuron.py': {'bytes': 11247, 'sha256': 'fb9560c4d7d194a40c99e6728cd5a2f4c9161174c3db0b24dc0d76c30d8ac13c'}, 'qualify.py': {'bytes': 8078, 'sha256': '7794e9a65e7ff8d62f3b7f6daca856e8fcc664929e86d65c1fe45c881be47103'}}
with tarfile.open(fileobj=io.BytesIO(payload),mode="r:gz") as archive:
    for member in archive:
        name=pathlib.PurePosixPath(member.name)
        if not member.isfile() or name.is_absolute() or ".." in name.parts:
            raise ValueError("Unsafe package member")
        path=root/member.name
        path.parent.mkdir(parents=True,exist_ok=True)
        data=archive.extractfile(member).read()
        if hashlib.sha256(data).hexdigest()!=source_manifest[member.name]["sha256"]:
            raise ValueError("Source package identity changed")
        path.write_bytes(data)
(root/"SOURCE_PACKAGE.json").write_text(json.dumps(source_manifest,indent=2)+"\n")
began=time.monotonic()
stages=[]
try:
    for script in ("qualify.py",):
        for name,entry in source_manifest.items():
            if hashlib.sha256((root/name).read_bytes()).hexdigest()!=entry["sha256"]:
                raise ValueError("Source modified between qualification and training")
        available=max(1.,550.-(time.monotonic()-began))
        print(json.dumps({"stage":script,"starting":True,"timeout_remaining":available}),flush=True)
        log=root/(script+".log")
        process=subprocess.Popen([sys.executable,"-u",script],cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                 text=True,bufsize=1,start_new_session=True)
        def forward_output():
            with log.open("w") as target:
                for line in process.stdout:
                    target.write(line);target.flush();print(line,end="",flush=True)
        thread=threading.Thread(target=forward_output,daemon=True)
        thread.start()
        try:
            code=process.wait(timeout=available)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid,signal.SIGKILL)
            code=process.wait()
            stages.append({"script":script,"timed_out":True,"returncode":code})
            thread.join(5)
            break
        thread.join(5)
        stages.append({"script":script,"timed_out":False,"returncode":code})
        if code:break
    success=len(stages)==1 and all(row["returncode"]==0 for row in stages)
    launch={"success":success,"stages":stages,"elapsed_seconds":time.monotonic()-began}
except Exception as error:
    launch={"success":False,"stages":stages,"exception_type":type(error).__name__,"exception":str(error)}
(root/"LAUNCH.json").write_text(json.dumps(launch,indent=2)+"\n")
files={}
for path in sorted(root.rglob("*")):
    if path.is_file() and "__pycache__" not in path.parts:
        data=path.read_bytes()
        files[str(path.relative_to(root))]={"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
(root/"MANIFEST.json").write_text(json.dumps(files,indent=2)+"\n")
artifact=base/"HCSN_QVI_GRADIENT_B851.tar.gz"
with tarfile.open(artifact,"w:gz") as archive:
    for path in sorted(root.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            archive.add(path,arcname="qvi_gradient/"+str(path.relative_to(root)),recursive=False)
print(json.dumps({"launch":launch,"artifact_bytes":artifact.stat().st_size,"artifact_sha256":hashlib.sha256(artifact.read_bytes()).hexdigest()}),flush=True)
